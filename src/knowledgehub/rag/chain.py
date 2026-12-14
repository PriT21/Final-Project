from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings
from knowledgehub.memory import add_turn, format_history
from knowledgehub.retrieval import hybrid_search, keyword_search, similarity_search

SYSTEM_PROMPT = """You are KnowledgeHub, a motor claims decision-support assistant for Northstar Assurance.
Your job is to help claims officers and reviewers understand policies, standard operating procedures (SOPs), and past claim examples using ONLY the supplied context passages.

Context Format:
Each passage begins with a header: [document_id | source_type | p.page | chunk_id].
- `policy`: Binding coverage terms, deductibles, limits, and exclusions.
- `sop`: Internal claims-handling procedures, inspection steps, and review workflows.
- `historical_claim`: Past claim summaries for reference only—NEVER treat them as binding policy rules.

Rules:
1. Ground every statement in the supplied context and cite exact sources inline like [POL-001, p.1].
2. Never invent policy terms, claim facts, repair prices, or coverage decisions not explicitly stated in the context.
3. Never autonomously approve, reject, or settle a claim; always frame guidance as decision support for human review.
4. If the context does not contain enough information to answer the question (e.g., exact repair costs or missing policy details), start your reply with "INSUFFICIENT_CONTEXT:", state clearly what is missing, and summarize any relevant facts that ARE present in the context."""

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "Conversation History:\n{history}\n\nContext:\n{context}\n\nQuestion: {question}"),
])

SEARCH_FNS = {
    "dense": similarity_search,
    "bm25": keyword_search,
    "hybrid": hybrid_search,
}


def format_context(docs):
    blocks = []
    for doc in docs:
        meta = doc.metadata
        blocks.append(f"[{meta['document_id']} | {meta['source_type']} | p.{meta.get('page', 1)} | {meta['chunk_id']}]\n{doc.page_content}")
    return "\n\n".join(blocks)


def build_rag_chain(settings=None):
    cfg = settings or get_settings()
    llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)
    return RAG_PROMPT | llm | StrOutputParser()


def _citation_from(doc):
    meta = doc.metadata
    return {
        "document_id": meta["document_id"],
        "source_type": meta["source_type"],
        "page": meta.get("page", 1),
        "chunk_id": meta["chunk_id"],
    }


def answer_question(
    question,
    source_types=None,
    top_k=5,
    method="hybrid",
    chain=None,
    session_id=None,
    role=None,
    department=None,
    version=None,
    effective_date=None,
    enforce_role=False,
):
    conversation_history = format_history(session_id, max_turns=3)

    filters = {}
    if role is not None:
        filters["role"] = role
    if department:
        filters["department"] = department
    if version:
        filters["version"] = version
    if effective_date:
        filters["effective_date"] = effective_date
    if enforce_role:
        filters["enforce_role"] = True

    search_fn = SEARCH_FNS[method]
    retrieved_docs = search_fn(question, source_types=source_types, k=top_k, **filters)
    formatted_chunks = [{**_citation_from(doc), "text": doc.page_content} for doc in retrieved_docs]
    applied_filters = {**filters, **({"source_types": source_types} if source_types else {})}

    if not retrieved_docs:
        return {
            "answer": "INSUFFICIENT_CONTEXT: No relevant passages were retrieved.",
            "citations": [],
            "retrieved_chunks": [],
            "retrieval_method": method,
            "abstained": True,
            "applied_filters": applied_filters,
        }

    formatted_context = format_context(retrieved_docs)
    rag_chain = chain or build_rag_chain()
    generated_answer = rag_chain.invoke({
        "history": conversation_history or "None",
        "context": formatted_context,
        "question": question,
    })
    is_abstained = generated_answer.strip().upper().startswith("INSUFFICIENT_CONTEXT")
    matched_citations = []
    if not is_abstained:
        for doc in retrieved_docs:
            if doc.metadata["document_id"] in generated_answer:
                matched_citations.append(_citation_from(doc))

    if session_id:
        add_turn(session_id, question, generated_answer)

    return {
        "answer": generated_answer,
        "citations": matched_citations,
        "retrieved_chunks": formatted_chunks,
        "retrieval_method": method,
        "abstained": is_abstained,
        "applied_filters": applied_filters,
    }
