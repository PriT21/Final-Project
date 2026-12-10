from pathlib import Path
from typing import TypedDict
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from knowledgehub.agents.specialists import (
    assessment_coordinator,
    evidence_specialist,
    policy_specialist,
)
from knowledgehub.retrieval import hybrid_search
from knowledgehub.services.reviews import (
    create_review_request,
    get_review,
    record_review_decision,
)
from knowledgehub.tools import (
    calculate_repair_estimate,
    get_claim_details,
    lookup_policy_coverage,
)

_CHECKPOINTER = InMemorySaver()
VALID_DECISIONS = {"approve", "override", "request_more_information"}


class HumanReviewState(TypedDict):
    claim_id: str
    role: str
    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict
    policy_findings: dict
    evidence_findings: dict
    coordinator_report: dict
    ai_recommendation: str
    human_decision: str
    reviewer_id: str
    reason: str
    status: str


def _prepare_nodes(search_fn=None, llm=None):
    def load_and_tools(state: HumanReviewState) -> dict:
        claim = get_claim_details.invoke({"claim_id": state["claim_id"]})
        if not claim.get("ok"):
            return {**state, "claim": claim, "status": "claim_not_found"}
        policy_res = lookup_policy_coverage.invoke({
            "policy_number": claim["policy_number"],
            "incident_date": claim["incident_date"],
            "damage_type": claim["damage_type"],
        })
        fn = search_fn or hybrid_search
        docs = fn(f"{claim['damage_type']} {claim.get('reported_description', '')}".strip(), k=5, role=state.get("role", "claims_officer"))
        evidence = []
        for d in docs:
            evidence.append({
                "document_id": d.metadata["document_id"],
                "source_type": d.metadata["source_type"],
                "page": d.metadata.get("page", 1),
                "chunk_id": d.metadata["chunk_id"],
            })
        est = calculate_repair_estimate.invoke({
            "damage_type": claim["damage_type"],
            "vehicle_type": claim["vehicle_type"],
            "severity": claim["severity"],
        })
        return {**state, "claim": claim, "policy_result": policy_res, "retrieved_evidence": evidence, "estimate": est}

    def policy_node(state: HumanReviewState) -> dict:
        return policy_specialist(state, llm=llm)

    def evidence_node(state: HumanReviewState) -> dict:
        return evidence_specialist(state, llm=llm)

    def coordinator_node(state: HumanReviewState) -> dict:
        return assessment_coordinator(state)

    def human_review_node(state: HumanReviewState) -> dict:
        payload = interrupt({
            "claim_id": state["claim_id"],
            "ai_recommendation": state["ai_recommendation"],
            "policy_findings": state["policy_findings"],
            "evidence_findings": state["evidence_findings"],
        })
        return {
            **state,
            "human_decision": payload["decision"],
            "reviewer_id": payload["reviewer_id"],
            "reason": payload.get("reason", ""),
            "status": f"reviewed:{payload['decision']}",
        }

    return load_and_tools, policy_node, evidence_node, coordinator_node, human_review_node


def build_review_graph(checkpointer=None, search_fn=None, llm=None):
    load_and_tools, policy_node, evidence_node, coordinator_node, human_review_node = _prepare_nodes(search_fn, llm=llm)
    builder = StateGraph(HumanReviewState)
    builder.add_node("load_and_tools", load_and_tools)
    builder.add_node("policy_specialist", policy_node)
    builder.add_node("evidence_specialist", evidence_node)
    builder.add_node("coordinator", coordinator_node)
    builder.add_node("human_review", human_review_node)

    builder.add_edge(START, "load_and_tools")
    builder.add_conditional_edges("load_and_tools", lambda s: "policy_specialist" if s["claim"].get("ok") else END)
    builder.add_edge("policy_specialist", "evidence_specialist")
    builder.add_edge("evidence_specialist", "coordinator")
    builder.add_edge("coordinator", "human_review")
    builder.add_edge("human_review", END)

    return builder.compile(checkpointer=checkpointer or _CHECKPOINTER)


def submit_for_review(
    claim_id: str,
    role: str = "claims_officer",
    db_file: Path | None = None,
    search_fn=None,
    llm=None,
) -> dict:
    thread_id = f"review-{claim_id}-{uuid.uuid4().hex[:6]}"
    graph = build_review_graph(checkpointer=_CHECKPOINTER, search_fn=search_fn, llm=llm)
    initial: HumanReviewState = {
        "claim_id": claim_id,
        "role": role,
        "claim": {},
        "policy_result": {},
        "retrieved_evidence": [],
        "estimate": {},
        "policy_findings": {},
        "evidence_findings": {},
        "coordinator_report": {},
        "ai_recommendation": "",
        "human_decision": "",
        "reviewer_id": "",
        "reason": "",
        "status": "",
    }
    paused = graph.invoke(initial, config={"configurable": {"thread_id": thread_id}})
    if paused.get("status") == "claim_not_found":
        return {"ok": False, "error_code": "CLAIM_NOT_FOUND", "claim_id": claim_id}

    review = create_review_request(
        claim_id=claim_id,
        thread_id=thread_id,
        ai_recommendation=paused["ai_recommendation"],
        evidence_refs=paused["retrieved_evidence"],
        db_file=db_file,
    )
    return {
        "ok": True,
        "review_id": review["review_id"],
        "claim_id": claim_id,
        "thread_id": thread_id,
        "status": review["status"],
        "ai_recommendation": paused["ai_recommendation"],
        "policy_findings": paused["policy_findings"],
        "evidence_findings": paused["evidence_findings"],
    }


def decide_review(
    review_id: str,
    decision: str,
    reviewer_id: str,
    reason: str = "",
    db_file: Path | None = None,
    search_fn=None,
) -> dict:
    if decision not in VALID_DECISIONS:
        return {"ok": False, "error_code": "VALIDATION_ERROR", "detail": f"decision must be one of {sorted(VALID_DECISIONS)}"}
    if decision == "override" and not reason.strip():
        return {"ok": False, "error_code": "REASON_REQUIRED", "detail": "Override requires a non-empty reason."}

    review = get_review(review_id, db_file=db_file)
    if not review:
        return {"ok": False, "error_code": "REVIEW_NOT_FOUND"}

    graph = build_review_graph(checkpointer=_CHECKPOINTER, search_fn=search_fn)
    resumed = graph.invoke(
        Command(resume={"decision": decision, "reviewer_id": reviewer_id, "reason": reason}),
        config={"configurable": {"thread_id": review["thread_id"]}},
    )
    recorded = record_review_decision(review_id, decision, reviewer_id, reason, db_file=db_file)
    return {
        "ok": True,
        "review": recorded["review"],
        "ai_recommendation": resumed["ai_recommendation"],
        "human_decision": resumed["human_decision"],
        "status": recorded["review"]["status"],
    }
