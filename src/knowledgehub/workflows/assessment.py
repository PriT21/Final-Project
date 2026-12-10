import operator
import time
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from knowledgehub.retrieval import hybrid_search
from knowledgehub.tools import (
    calculate_repair_estimate,
    get_claim_details,
    lookup_policy_coverage,
)


class ClaimAssessmentState(TypedDict):
    claim_id: str
    role: str
    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict
    preliminary_report: dict
    missing_information: list[str]
    errors: Annotated[list[str], operator.add]
    trace: Annotated[list[dict], operator.add]
    status: str


def _trace_entry(node: str, start: float, status: str, summary: str) -> dict:
    return {
        "node": node,
        "duration_ms": round((time.perf_counter() - start) * 1000, 2),
        "status": status,
        "summary": summary,
    }


def load_claim(state: ClaimAssessmentState) -> dict:
    t0 = time.perf_counter()
    claim = get_claim_details.invoke({"claim_id": state["claim_id"]})
    if not claim.get("ok"):
        err = claim.get("error_code", "CLAIM_NOT_FOUND")
        return {
            "claim": claim,
            "status": "claim_not_found",
            "errors": [err],
            "trace": [_trace_entry("load_claim", t0, "error", err)],
        }

    missing = []
    for m in claim.get("evidence_missing", []):
        if not m.endswith("_if_required"):
            missing.append(m)
    return {
        "claim": claim,
        "missing_information": missing,
        "status": "claim_loaded",
        "trace": [_trace_entry("load_claim", t0, "ok", f"Loaded {state['claim_id']}")],
    }


def check_policy(state: ClaimAssessmentState) -> dict:
    t0 = time.perf_counter()
    c = state["claim"]
    result = lookup_policy_coverage.invoke({
        "policy_number": c["policy_number"],
        "incident_date": c["incident_date"],
        "damage_type": c["damage_type"],
    })
    return {
        "policy_result": result,
        "trace": [_trace_entry("check_policy", t0, "ok", f"coverage={result.get('coverage_result')}")],
    }


def retrieve_evidence(state: ClaimAssessmentState, search_fn=None) -> dict:
    t0 = time.perf_counter()
    c = state["claim"]
    query = f"{c['damage_type']} {c.get('reported_description', '')}".strip()
    fn = search_fn or hybrid_search
    docs = fn(query, k=4, role=state.get("role", "claims_officer"))
    evidence = []
    for d in docs:
        evidence.append({
            "document_id": d.metadata["document_id"],
            "source_type": d.metadata["source_type"],
            "page": d.metadata.get("page", 1),
            "chunk_id": d.metadata["chunk_id"],
        })
    return {
        "retrieved_evidence": evidence,
        "trace": [_trace_entry("retrieve_evidence", t0, "ok", f"chunks={len(evidence)}")],
    }


def calculate_estimate(state: ClaimAssessmentState) -> dict:
    t0 = time.perf_counter()
    c = state["claim"]
    est = calculate_repair_estimate.invoke({
        "damage_type": c["damage_type"],
        "vehicle_type": c["vehicle_type"],
        "severity": c["severity"],
    })
    return {
        "estimate": est,
        "trace": [_trace_entry("calculate_estimate", t0, "ok" if est.get("ok") else "error", f"total={est.get('total')}")],
    }


def prepare_assessment(state: ClaimAssessmentState) -> dict:
    t0 = time.perf_counter()
    c = state["claim"]
    p = state["policy_result"]
    report = {
        "claim_id": state["claim_id"],
        "summary": c.get("reported_description", ""),
        "policy_status": "active" if p.get("policy_active_on_date") else "inactive",
        "coverage_result": p.get("coverage_result"),
        "citations": state.get("retrieved_evidence", []),
        "missing_information": state.get("missing_information", []),
        "estimate": state.get("estimate", {}),
        "uncertainty": "Preliminary assessment only; final decision requires human review.",
    }
    return {
        "preliminary_report": report,
        "trace": [_trace_entry("prepare_assessment", t0, "ok", "Report prepared")],
    }


def route_assessment(state: ClaimAssessmentState) -> dict:
    t0 = time.perf_counter()
    p = state.get("policy_result", {})
    if not p.get("policy_active_on_date"):
        route = "needs_review"
    elif state.get("missing_information"):
        route = "needs_information"
    elif p.get("coverage_result") == "not_covered":
        route = "needs_review"
    else:
        route = "ready_for_human_review"

    return {
        "status": route,
        "trace": [_trace_entry("route_assessment", t0, "ok", f"route={route}")],
    }


def build_assessment_graph(checkpointer=None, search_fn=None):
    builder = StateGraph(ClaimAssessmentState)
    builder.add_node("load_claim", load_claim)
    builder.add_node("check_policy", check_policy)
    builder.add_node("retrieve_evidence", lambda s: retrieve_evidence(s, search_fn=search_fn))
    builder.add_node("calculate_estimate", calculate_estimate)
    builder.add_node("prepare_assessment", prepare_assessment)
    builder.add_node("route_assessment", route_assessment)

    builder.add_edge(START, "load_claim")
    builder.add_conditional_edges("load_claim", lambda s: "check_policy" if s["claim"].get("ok") else END)
    builder.add_edge("check_policy", "retrieve_evidence")
    builder.add_edge("retrieve_evidence", "calculate_estimate")
    builder.add_edge("calculate_estimate", "prepare_assessment")
    builder.add_edge("prepare_assessment", "route_assessment")
    builder.add_edge("route_assessment", END)

    return builder.compile(checkpointer=checkpointer or InMemorySaver())


def run_preliminary_assessment(
    claim_id: str,
    role: str = "claims_officer",
    thread_id: str | None = None,
    recursion_limit: int = 12,
    search_fn=None,
) -> dict:
    graph = build_assessment_graph(search_fn=search_fn)
    initial_state: ClaimAssessmentState = {
        "claim_id": claim_id,
        "role": role,
        "claim": {},
        "policy_result": {},
        "retrieved_evidence": [],
        "estimate": {},
        "preliminary_report": {},
        "missing_information": [],
        "errors": [],
        "trace": [],
        "status": "",
    }
    config = {
        "configurable": {"thread_id": thread_id or f"assess-{claim_id}"},
        "recursion_limit": recursion_limit,
    }
    result = graph.invoke(initial_state, config=config)

    if result["status"] == "claim_not_found":
        return {
            "claim_id": claim_id,
            "status": "claim_not_found",
            "errors": result["errors"],
            "trace": result["trace"],
            "recommendation": "Verify claim ID; no claim record found.",
        }

    report = result["preliminary_report"]
    return {
        "claim_id": claim_id,
        "policy_status": report["policy_status"],
        "coverage_result": report["coverage_result"],
        "citations": report["citations"],
        "missing_information": report["missing_information"],
        "estimate": report["estimate"],
        "recommendation": report["uncertainty"],
        "status": result["status"],
        "trace": result["trace"],
    }
