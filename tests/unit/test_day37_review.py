from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

import knowledgehub.api.main as api_main
from knowledgehub.services import get_case_audit
from knowledgehub.workflows import decide_review, submit_for_review

_FAKE_LLM = RunnableLambda(lambda _: "Specialist summary.")


def _fake_search(query, k=5, role="claims_officer"):
    return [
        Document(
            page_content="Comprehensive policy wording",
            metadata={"document_id": "POL-001", "source_type": "policy", "page": 1, "chunk_id": "POL-001-chunk-00"},
        ),
        Document(
            page_content="Collect accident photos before assessment",
            metadata={"document_id": "SOP-002", "source_type": "sop", "page": 1, "chunk_id": "SOP-002-chunk-00"},
        ),
    ]


def test_submit_and_approve_branch(tmp_path: Path):
    db = tmp_path / "app.db"
    sub = submit_for_review("CLM-1004", db_file=db, search_fn=_fake_search, llm=_FAKE_LLM)
    assert sub["ok"] is True
    assert sub["status"] == "awaiting_human_review"
    assert sub["ai_recommendation"] == "ready_for_human_review"

    res = decide_review(sub["review_id"], "approve", "rev-01", "Looks complete", db_file=db, search_fn=_fake_search)
    assert res["ok"] is True
    assert res["status"] == "approved_for_next_step"
    assert res["ai_recommendation"] == "ready_for_human_review"


def test_override_requires_reason_and_preserves_ai_recommendation(tmp_path: Path):
    db = tmp_path / "app.db"
    sub = submit_for_review("CLM-1004", db_file=db, search_fn=_fake_search, llm=_FAKE_LLM)

    bad = decide_review(sub["review_id"], "override", "rev-02", "", db_file=db, search_fn=_fake_search)
    assert bad["ok"] is False
    assert bad["error_code"] == "REASON_REQUIRED"

    good = decide_review(sub["review_id"], "override", "rev-02", "Escalate to SIU", db_file=db, search_fn=_fake_search)
    assert good["ok"] is True
    assert good["status"] == "overridden_by_reviewer"
    assert good["review"]["ai_recommendation"] == "ready_for_human_review"
    assert good["review"]["human_decision"] == "override"
    assert good["review"]["reason"] == "Escalate to SIU"


def test_request_more_information_and_audit_trail(tmp_path: Path):
    db = tmp_path / "app.db"
    sub = submit_for_review("CLM-1003", db_file=db, search_fn=_fake_search, llm=_FAKE_LLM)
    assert sub["ai_recommendation"] == "needs_information"

    res = decide_review(
        sub["review_id"],
        "request_more_information",
        "rev-03",
        "Upload close_up_damage_photos",
        db_file=db,
        search_fn=_fake_search,
    )
    assert res["status"] == "more_information_requested"

    events = get_case_audit("CLM-1003", db_file=db)
    assert len(events) == 2
    assert events[0]["decision"] == "submitted"
    assert events[1]["decision"] == "request_more_information"
    assert events[1]["actor_id"] == "rev-03"


def test_day37_review_endpoints(monkeypatch):
    monkeypatch.setattr(api_main, "submit_for_review", lambda claim_id, role="claims_officer": {"ok": True, "review_id": "REV-1", "claim_id": claim_id})
    monkeypatch.setattr(api_main, "decide_review", lambda review_id, decision, reviewer_id, reason="": {"ok": True, "review_id": review_id, "decision": decision})
    monkeypatch.setattr(api_main, "get_case_audit", lambda case_id: [{"case_id": case_id, "decision": "submitted"}])

    client = TestClient(api_main.app)
    assert client.post("/claims/CLM-1004/submit-for-review").json()["review_id"] == "REV-1"
    assert client.post("/reviews/REV-1/decision", json={"decision": "approve", "reviewer_id": "rev-01"}).json()["decision"] == "approve"
    assert client.get("/cases/CLM-1004/audit").json()["events"][0]["decision"] == "submitted"
