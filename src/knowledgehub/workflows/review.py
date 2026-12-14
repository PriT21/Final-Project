from pathlib import Path
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from knowledgehub.services.reviews import (
    create_review_request,
    get_review,
    record_review_decision,
)
from knowledgehub.workflows.graph import SHARED_CHECKPOINTER, build_claim_graph
from knowledgehub.workflows.state import (
    ClaimWorkflowState as HumanReviewState,
    create_initial_state,
    serialize_messages,
)

VALID_DECISIONS = {"approve", "decline", "override", "request_more_information"}
build_review_graph = build_claim_graph


def run_preliminary_assessment(
    claim_id: str,
    role: str = "claims_officer",
    thread_id: str | None = None,
    recursion_limit: int = 12,
    search_fn=None,
) -> dict:
    """Run the assessment-only path (mode='assess') through the unified graph:
    1. Build the claim graph with a fresh InMemorySaver checkpointer.
    2. Invoke load_claim -> check_policy -> retrieve_evidence -> calculate_estimate -> prepare_assessment -> route_assessment.
    3. Return the preliminary report, trace, and serialized messages (or claim_not_found).
    """
    assessment_graph = build_claim_graph(checkpointer=InMemorySaver(), search_fn=search_fn)
    graph_config = {
        "configurable": {"thread_id": thread_id or f"assess-{claim_id}"},
        "recursion_limit": recursion_limit,
    }
    initial_state = create_initial_state(claim_id=claim_id, role=role, mode="assess")
    graph_result = assessment_graph.invoke(initial_state, config=graph_config)
    serialized_messages = serialize_messages(graph_result.get("messages", []))

    if graph_result["status"] == "claim_not_found":
        return {
            "claim_id": claim_id,
            "status": "claim_not_found",
            "errors": graph_result["errors"],
            "trace": graph_result["trace"],
            "messages": serialized_messages,
        }

    return {
        **graph_result["preliminary_report"],
        "status": graph_result["status"],
        "trace": graph_result["trace"],
        "messages": serialized_messages,
    }


def submit_for_review(
    claim_id: str,
    role: str = "claims_officer",
    db_file: Path | None = None,
    search_fn=None,
    llm=None,
) -> dict:
    """Submit a claim for multi-agent + human-in-the-loop review:
    1. Generate a unique thread_id and invoke the unified graph with mode='review' using SHARED_CHECKPOINTER.
    2. Run assessment nodes + policy_specialist -> evidence_specialist -> coordinator, then pause at human_review interrupt().
    3. Persist the pending review request in SQLite and return the review_id, specialist findings, and messages.
    """
    thread_id = f"review-{claim_id}-{uuid.uuid4().hex[:6]}"
    review_graph = build_claim_graph(checkpointer=SHARED_CHECKPOINTER, search_fn=search_fn, llm=llm)
    graph_config = {"configurable": {"thread_id": thread_id}}
    initial_state = create_initial_state(claim_id=claim_id, role=role, mode="review")

    paused_state = review_graph.invoke(initial_state, config=graph_config)
    if paused_state.get("status") == "claim_not_found":
        return {"ok": False, "error_code": "CLAIM_NOT_FOUND", "claim_id": claim_id}

    review_record = create_review_request(
        claim_id=claim_id,
        thread_id=thread_id,
        ai_recommendation=paused_state["ai_recommendation"],
        evidence_refs=paused_state["retrieved_evidence"],
        db_file=db_file,
    )
    return {
        "ok": True,
        "review_id": review_record["review_id"],
        "claim_id": claim_id,
        "thread_id": thread_id,
        "status": review_record["status"],
        "ai_recommendation": paused_state["ai_recommendation"],
        "policy_findings": paused_state["policy_findings"],
        "evidence_findings": paused_state["evidence_findings"],
        "messages": serialize_messages(paused_state.get("messages", [])),
    }


def decide_review(
    review_id: str,
    decision: str,
    reviewer_id: str,
    reason: str = "",
    db_file: Path | None = None,
    search_fn=None,
) -> dict:
    """Record a human reviewer's decision and resume the paused workflow:
    1. Validate the decision ('approve', 'override', 'request_more_information') and require a reason for overrides.
    2. Load the review record from SQLite and resume the paused graph at human_review using Command(resume=...).
    3. Save the decision + audit event in SQLite and return the updated review and messages.
    """
    if decision not in VALID_DECISIONS:
        return {
            "ok": False,
            "error_code": "VALIDATION_ERROR",
            "detail": f"decision must be one of {sorted(VALID_DECISIONS)}",
        }
    if decision == "override" and not reason.strip():
        return {
            "ok": False,
            "error_code": "REASON_REQUIRED",
            "detail": "Override requires a non-empty reason.",
        }

    existing_review = get_review(review_id, db_file=db_file)
    if not existing_review:
        return {"ok": False, "error_code": "REVIEW_NOT_FOUND"}

    review_graph = build_claim_graph(checkpointer=SHARED_CHECKPOINTER, search_fn=search_fn)
    graph_config = {"configurable": {"thread_id": existing_review["thread_id"]}}
    saved_state = review_graph.get_state(graph_config).values

    if saved_state and "claim_id" in saved_state:
        resume_command = Command(resume={"decision": decision, "reviewer_id": reviewer_id, "reason": reason})
        resumed_state = review_graph.invoke(resume_command, config=graph_config)
        ai_rec = resumed_state["ai_recommendation"]
        human_dec = resumed_state["human_decision"]
        msgs = serialize_messages(resumed_state.get("messages", []))
    else:
        ai_rec = existing_review["ai_recommendation"]
        human_dec = decision
        msgs = []

    recorded_result = record_review_decision(review_id, decision, reviewer_id, reason, db_file=db_file)
    if not recorded_result.get("ok"):
        return recorded_result

    return {
        "ok": True,
        "review": recorded_result["review"],
        "ai_recommendation": ai_rec,
        "human_decision": human_dec,
        "status": recorded_result["review"]["status"],
        "messages": msgs,
    }
