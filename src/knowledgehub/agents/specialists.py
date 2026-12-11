from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings


def _ask_llm(system_prompt: str, user_prompt: str, llm=None) -> str:
    if llm is None:
        settings = get_settings()
        llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.gemini_api_key,
            temperature=0,
        )
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{text}"),
    ])
    chain = prompt | llm | StrOutputParser()
    return chain.invoke({"text": user_prompt})


def _filter_evidence_by_type(state: dict, source_type: str) -> list[dict]:
    matching_docs = []
    for document in state.get("retrieved_evidence", []):
        if document.get("source_type") == source_type:
            matching_docs.append(document)
    return matching_docs


def policy_specialist(state: dict, llm=None) -> dict:
    policy_result = state["policy_result"]
    policy_citations = _filter_evidence_by_type(state, "policy")
    rule_ids = policy_result.get("rule_ids", [])

    policy_summary = _ask_llm(
        system_prompt="Summarise applicable policy clauses and exclusions in 2 short sentences.",
        user_prompt=f"Coverage: {policy_result.get('coverage_result')}, Rules: {rule_ids}, Docs: {policy_citations}",
        llm=llm,
    )
    return {
        "policy_findings": {
            "summary": policy_summary,
            "citations": policy_citations,
            "rules": rule_ids,
        }
    }


def evidence_specialist(state: dict, llm=None) -> dict:
    claim_details = state["claim"]
    sop_citations = _filter_evidence_by_type(state, "sop")

    missing_evidence = []
    for item in claim_details.get("evidence_missing", []):
        if not item.endswith("_if_required"):
            missing_evidence.append(item)

    evidence_summary = _ask_llm(
        system_prompt="Summarise present/missing evidence and next SOP step in 2 short sentences.",
        user_prompt=f"Present: {claim_details.get('evidence_present', [])}, Missing: {missing_evidence}, Docs: {sop_citations}",
        llm=llm,
    )
    return {
        "evidence_findings": {
            "summary": evidence_summary,
            "evidence_missing": missing_evidence,
            "citations": sop_citations,
        }
    }


def assessment_coordinator(state: dict) -> dict:
    policy_result = state["policy_result"]
    missing_items = state["evidence_findings"].get("evidence_missing", [])

    is_inactive_or_excluded = (
        not policy_result.get("policy_active_on_date")
        or policy_result.get("coverage_result") == "not_covered"
    )
    if is_inactive_or_excluded:
        recommendation = "needs_review"
    elif missing_items:
        recommendation = "needs_information"
    else:
        recommendation = "ready_for_human_review"

    return {
        "ai_recommendation": recommendation,
        "coordinator_report": {"ai_recommendation": recommendation},
    }
