from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from knowledgehub.agents.specialists import (
    assessment_coordinator,
    evidence_specialist,
    policy_specialist,
)


class SpecialistState(TypedDict):
    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict
    next_worker: str
    policy_findings: dict
    evidence_findings: dict
    coordinator_report: dict
    ai_recommendation: str


def supervisor_node(state: SpecialistState) -> dict:
    if not state.get("policy_findings"):
        return {**state, "next_worker": "policy_specialist"}
    if not state.get("evidence_findings"):
        return {**state, "next_worker": "evidence_specialist"}
    return {**state, "next_worker": "assessment_coordinator"}


def build_specialist_graph(llm=None):
    def run_policy(state: SpecialistState) -> dict:
        return policy_specialist(state, llm=llm)

    def run_evidence(state: SpecialistState) -> dict:
        return evidence_specialist(state, llm=llm)

    builder = StateGraph(SpecialistState)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("policy_specialist", run_policy)
    builder.add_node("evidence_specialist", run_evidence)
    builder.add_node("assessment_coordinator", assessment_coordinator)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        lambda s: s["next_worker"],
        {
            "policy_specialist": "policy_specialist",
            "evidence_specialist": "evidence_specialist",
            "assessment_coordinator": "assessment_coordinator",
        },
    )
    builder.add_edge("policy_specialist", "supervisor")
    builder.add_edge("evidence_specialist", "supervisor")
    builder.add_edge("assessment_coordinator", END)
    return builder.compile()
