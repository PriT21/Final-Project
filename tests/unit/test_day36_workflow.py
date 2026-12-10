from fastapi.testclient import TestClient
from langchain_core.documents import Document

import knowledgehub.api.main as api_main
from knowledgehub.workflows import run_preliminary_assessment


def _fake_search(query, k=4, role="claims_officer"):
    return [
        Document(
            page_content="Comprehensive cover applies during active policy period.",
            metadata={"document_id": "POL-001", "source_type": "policy", "page": 1, "chunk_id": "POL-001-chunk-00"},
        )
    ]


def test_clm_1004_ready_for_human_review():
    res = run_preliminary_assessment("CLM-1004", search_fn=_fake_search)
    assert res["status"] == "ready_for_human_review"
    assert res["policy_status"] == "active"
    assert res["estimate"]["ok"] is True
    assert [t["node"] for t in res["trace"]] == [
        "load_claim",
        "check_policy",
        "retrieve_evidence",
        "calculate_estimate",
        "prepare_assessment",
        "route_assessment",
    ]


def test_expired_policy_routes_to_needs_review():
    res = run_preliminary_assessment("CLM-1005", search_fn=_fake_search)
    assert res["status"] == "needs_review"
    assert res["policy_status"] == "inactive"


def test_missing_mandatory_evidence_routes_to_needs_information():
    res = run_preliminary_assessment("CLM-1003", search_fn=_fake_search)
    assert res["status"] == "needs_information"
    assert "close_up_damage_photos" in res["missing_information"]


def test_unknown_claim_exits_early():
    res = run_preliminary_assessment("CLM-9999", search_fn=_fake_search)
    assert res["status"] == "claim_not_found"
    assert res["errors"] == ["CLAIM_NOT_FOUND"]
    assert len(res["trace"]) == 1


def test_preliminary_assessment_endpoint(monkeypatch):
    monkeypatch.setattr(
        api_main,
        "run_preliminary_assessment",
        lambda claim_id, role="claims_officer": {"claim_id": claim_id, "status": "ready_for_human_review"},
    )
    client = TestClient(api_main.app)
    resp = client.post("/claims/CLM-1004/preliminary-assessment")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready_for_human_review"
