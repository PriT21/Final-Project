import time

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END
from langgraph.types import Command, interrupt

from knowledgehub.agents.specialists import (
    assessment_coordinator,
    evidence_specialist,
    policy_specialist,
)
from knowledgehub.retrieval.search import get_search_fn
from knowledgehub.tools import (
    calculate_repair_estimate,
    get_claim_details,
    lookup_policy_coverage,
)
from knowledgehub.workflows.state import ClaimWorkflowState, make_trace_entry


def _trace(state: ClaimWorkflowState, node_name: str, start_time: float, status: str, summary: str) -> list[dict]:
    return state.get("trace", []) + [make_trace_entry(node_name, start_time, status, summary)]


def load_claim(state: ClaimWorkflowState) -> Command:
    start_time = time.time()
    claim = get_claim_details.invoke({"claim_id": state["claim_id"]})
    if not claim.get("ok"):
        error_code = claim.get("error_code", "CLAIM_NOT_FOUND")
        return Command(
            goto=END,
            update={
                "claim": claim,
                "status": "claim_not_found",
                "errors": state.get("errors", []) + [error_code],
                "trace": _trace(state, "load_claim", start_time, "error", error_code),
                "messages": [HumanMessage(name="load_claim", content=f"Claim {state['claim_id']} not found ({error_code}).")],
            },
        )
    missing_items = [item for item in claim.get("evidence_missing", []) if not item.endswith("_if_required")]
    return Command(
        goto="check_policy",
        update={
            "claim": claim,
            "missing_information": missing_items,
            "status": "claim_loaded",
            "trace": _trace(state, "load_claim", start_time, "ok", f"Loaded {state['claim_id']}"),
            "messages": [HumanMessage(name="load_claim", content=f"Loaded {state['claim_id']} ({claim.get('damage_type')}, {claim.get('severity')}).")],
        },
    )


def check_policy(state: ClaimWorkflowState) -> dict:
    start_time = time.time()
    claim = state["claim"]
    coverage_result = lookup_policy_coverage.invoke({
        "policy_number": claim["policy_number"],
        "incident_date": claim["incident_date"],
        "damage_type": claim["damage_type"],
    })
    return {
        "policy_result": coverage_result,
        "trace": _trace(state, "check_policy", start_time, "ok", f"coverage={coverage_result.get('coverage_result')}"),
        "messages": [AIMessage(name="check_policy", content=f"Policy {claim['policy_number']}: {coverage_result.get('coverage_result')}.")],
    }


def retrieve_evidence(state: ClaimWorkflowState, search_fn=None) -> dict:
    start_time = time.time()
    claim = state["claim"]
    search_query = f"{claim['damage_type']} {claim.get('reported_description', '')}".strip()
    retriever = search_fn or get_search_fn()
    top_k = 4 if state.get("mode") == "assess" else 5
    documents = retriever(search_query, k=top_k, role=state.get("role", "claims_officer"))
    evidence = [
        {
            "document_id": document.metadata["document_id"],
            "source_type": document.metadata["source_type"],
            "page": document.metadata.get("page", 1),
            "chunk_id": document.metadata["chunk_id"],
        }
        for document in documents
    ]
    return {
        "retrieved_evidence": evidence,
        "trace": _trace(state, "retrieve_evidence", start_time, "ok", f"chunks={len(evidence)}"),
        "messages": [AIMessage(name="retrieve_evidence", content=f"Retrieved {len(evidence)} evidence chunks.")],
    }


def calculate_estimate(state: ClaimWorkflowState) -> dict:
    start_time = time.time()
    claim = state["claim"]
    repair_estimate = calculate_repair_estimate.invoke({
        "damage_type": claim["damage_type"],
        "vehicle_type": claim["vehicle_type"],
        "severity": claim["severity"],
    })
    return {
        "estimate": repair_estimate,
        "trace": _trace(
            state,
            "calculate_estimate",
            start_time,
            "ok" if repair_estimate.get("ok") else "error",
            f"total={repair_estimate.get('total')}",
        ),
        "messages": [AIMessage(name="calculate_estimate", content=f"Estimate: INR {repair_estimate.get('total', 'N/A')}.")],
    }


def prepare_assessment(state: ClaimWorkflowState) -> dict:
    start_time = time.time()
    policy_result = state["policy_result"]
    return {
        "preliminary_report": {
            "claim_id": state["claim_id"],
            "summary": state["claim"].get("reported_description", ""),
            "policy_status": "active" if policy_result.get("policy_active_on_date") else "inactive",
            "coverage_result": policy_result.get("coverage_result"),
            "citations": state.get("retrieved_evidence", []),
            "missing_information": state.get("missing_information", []),
            "estimate": state.get("estimate", {}),
            "uncertainty": "Preliminary assessment only; final decision requires human review.",
        },
        "trace": _trace(state, "prepare_assessment", start_time, "ok", "Report prepared"),
    }


def route_assessment(state: ClaimWorkflowState) -> Command:
    start_time = time.time()
    policy_result = state.get("policy_result", {})
    if not policy_result.get("policy_active_on_date") or policy_result.get("coverage_result") == "not_covered":
        route = "needs_review"
    elif state.get("missing_information"):
        route = "needs_information"
    else:
        route = "ready_for_human_review"
    return Command(
        goto=END if state.get("mode") == "assess" else "policy_specialist",
        update={"status": route, "trace": _trace(state, "route_assessment", start_time, "ok", f"route={route}")},
    )


def make_workflow_nodes(search_fn=None, llm=None) -> dict:
    def retrieve_node(state: ClaimWorkflowState) -> dict:
        return retrieve_evidence(state, search_fn=search_fn)

    def policy_node(state: ClaimWorkflowState) -> dict:
        specialist_output = policy_specialist(state, llm=llm)
        return {
            **specialist_output,
            "messages": [AIMessage(name="policy_specialist", content=specialist_output["policy_findings"].get("summary", ""))],
        }

    def evidence_node(state: ClaimWorkflowState) -> dict:
        specialist_output = evidence_specialist(state, llm=llm)
        return {
            **specialist_output,
            "messages": [AIMessage(name="evidence_specialist", content=specialist_output["evidence_findings"].get("summary", ""))],
        }

    def coordinator_node(state: ClaimWorkflowState) -> dict:
        coordinator_output = assessment_coordinator(state)
        return {
            **coordinator_output,
            "messages": [AIMessage(name="coordinator", content=f"Recommendation: {coordinator_output.get('ai_recommendation', '')}")],
        }

    def human_review_node(state: ClaimWorkflowState) -> dict:
        review_payload = interrupt({
            "claim_id": state["claim_id"],
            "ai_recommendation": state["ai_recommendation"],
            "policy_findings": state["policy_findings"],
            "evidence_findings": state["evidence_findings"],
        })
        decision = review_payload["decision"]
        reviewer_id = review_payload["reviewer_id"]
        reason = review_payload.get("reason", "")
        return {
            "human_decision": decision,
            "reviewer_id": reviewer_id,
            "reason": reason,
            "status": f"reviewed:{decision}",
            "messages": [HumanMessage(name=reviewer_id, content=f"Decision: {decision}" + (f" — {reason}" if reason else ""))],
        }

    return {
        "load_claim": load_claim,
        "check_policy": check_policy,
        "retrieve_evidence": retrieve_node,
        "calculate_estimate": calculate_estimate,
        "prepare_assessment": prepare_assessment,
        "route_assessment": route_assessment,
        "policy_specialist": policy_node,
        "evidence_specialist": evidence_node,
        "coordinator": coordinator_node,
        "human_review": human_review_node,
    }
