import json

from langchain_core.messages import AIMessage

from knowledgehub.agents import run_claim_assistant
from knowledgehub.config.settings import get_settings
from knowledgehub.tools import (
    calculate_repair_estimate,
    get_claim_details,
    lookup_policy_coverage,
)


def test_tool_test_cases_json():
    path = get_settings().data_evaluation_dir / "tool_test_cases.json"
    cases = json.loads(path.read_text(encoding="utf-8"))
    fns = {
        "get_claim_details": get_claim_details,
        "lookup_policy_coverage": lookup_policy_coverage,
        "calculate_repair_estimate": calculate_repair_estimate,
    }

    for case in cases:
        res = fns[case["tool"]].invoke(case["input"])
        exp = case["expected"]
        if exp == "success":
            assert res["ok"] is True
            assert res["claim_id"] == "CLM-1004"
            assert res["policy_number"] == "POLICY-5004"
        elif exp in {"CLAIM_NOT_FOUND", "VALIDATION_ERROR"}:
            assert res["ok"] is False
            assert res["error_code"] == exp
        elif exp in {"needs_review", "not_covered"}:
            assert res["ok"] is True
            assert res["coverage_result"] == exp
        elif exp == "deterministic_total":
            assert res["ok"] is True
            assert res == fns[case["tool"]].invoke(case["input"])


def test_invalid_date_rejected():
    res = lookup_policy_coverage.invoke({
        "policy_number": "POLICY-5004",
        "incident_date": "18-10-2026",
        "damage_type": "front_bumper",
    })
    assert res["ok"] is False
    assert res["error_code"] == "INVALID_DATE"


def test_run_claim_assistant_bounded_cycle():
    class FakeLLM:
        def __init__(self):
            self.calls = 0

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[{"name": "get_claim_details", "args": {"claim_id": "CLM-1004"}, "id": "call_1"}],
                )
            return AIMessage(content="Preliminary assessment: CLM-1004 is registered for human review.")

    out = run_claim_assistant("Review claim CLM-1004", llm=FakeLLM())
    assert len(out["trace"]) == 1
    assert out["trace"][0]["tool"] == "get_claim_details"
    assert out["trace"][0]["status"] == "ok"
    assert "preliminary" in out["answer"].lower()
