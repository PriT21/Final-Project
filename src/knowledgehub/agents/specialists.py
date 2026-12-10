from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings


def _ask_llm(system_msg: str, user_msg: str, llm=None) -> str:
    if llm is None:
        cfg = get_settings()
        llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)
    prompt = ChatPromptTemplate.from_messages([("system", system_msg), ("human", "{text}")])
    return (prompt | llm | StrOutputParser()).invoke({"text": user_msg})


def policy_specialist(state: dict, llm=None) -> dict:
    policy = state["policy_result"]
    docs = []
    for doc in state.get("retrieved_evidence", []):
        if doc.get("source_type") == "policy":
            docs.append(doc)

    summary = _ask_llm(
        "Summarise applicable policy clauses and exclusions in 2 short sentences.",
        f"Coverage: {policy.get('coverage_result')}, Rules: {policy.get('rule_ids')}, Docs: {docs}",
        llm=llm,
    )
    return {**state, "policy_findings": {"summary": summary, "citations": docs, "rules": policy.get("rule_ids", [])}}


def evidence_specialist(state: dict, llm=None) -> dict:
    claim = state["claim"]
    docs = []
    for doc in state.get("retrieved_evidence", []):
        if doc.get("source_type") == "sop":
            docs.append(doc)

    missing = []
    for item in claim.get("evidence_missing", []):
        if not item.endswith("_if_required"):
            missing.append(item)

    summary = _ask_llm(
        "Summarise present/missing evidence and next SOP step in 2 short sentences.",
        f"Present: {claim.get('evidence_present', [])}, Missing: {missing}, Docs: {docs}",
        llm=llm,
    )
    return {**state, "evidence_findings": {"summary": summary, "evidence_missing": missing, "citations": docs}}


def assessment_coordinator(state: dict) -> dict:
    policy = state["policy_result"]
    missing = state["evidence_findings"].get("evidence_missing", [])

    if not policy.get("policy_active_on_date") or policy.get("coverage_result") == "not_covered":
        recommendation = "needs_review"
    elif missing:
        recommendation = "needs_information"
    else:
        recommendation = "ready_for_human_review"

    return {**state, "ai_recommendation": recommendation, "coordinator_report": {"ai_recommendation": recommendation}}
