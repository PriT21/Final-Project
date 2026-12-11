import time
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ClaimWorkflowState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    mode: str
    claim_id: str
    role: str
    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict
    preliminary_report: dict
    missing_information: list[str]
    errors: list[str]
    trace: list[dict]
    policy_findings: dict
    evidence_findings: dict
    coordinator_report: dict
    ai_recommendation: str
    human_decision: str
    reviewer_id: str
    reason: str
    status: str


def make_trace_entry(node: str, start: float, status: str, summary: str) -> dict:
    return {
        "node": node,
        "duration_ms": round((time.time() - start) * 1000, 2),
        "status": status,
        "summary": summary,
    }


def serialize_messages(msgs: list[AnyMessage]) -> list[dict]:
    return [
        {
            "role": getattr(m, "type", "message"),
            "name": getattr(m, "name", None) or "agent",
            "content": str(m.content),
        }
        for m in (msgs or [])
    ]


def create_initial_state(claim_id: str, role: str, mode: str) -> ClaimWorkflowState:
    return {
        "messages": [],
        "mode": mode,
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
        "policy_findings": {},
        "evidence_findings": {},
        "coordinator_report": {},
        "ai_recommendation": "",
        "human_decision": "",
        "reviewer_id": "",
        "reason": "",
        "status": "",
    }
