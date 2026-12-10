from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings
from knowledgehub.memory import add_turn, format_history
from knowledgehub.retrieval import hybrid_search, keyword_search, rerank_search, similarity_search

SYSTEM_PROMPT = """You are KnowledgeHub, a motor claims assistant for Northstar Assurance.
Answer ONLY using the supplied context below.
Rules:
1. Cite exact sources inline like [POL-001, p.1].
2. Distinguish policies, SOPs, and historical claims. Treat historical_claim passages as past examples only, NEVER as binding policy rules.
3. Never invent claim facts not stated in the context.
4. If the context does not contain enough information to answer the question, start your reply with "INSUFFICIENT_CONTEXT:" and explain what is missing."""

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "Context:\n{context}\n\nQuestion: {question}"),
])

SEARCH_FNS = {
    "dense": similarity_search,
    "bm25": keyword_search,
    "hybrid": hybrid_search,
    "rerank": rerank_search,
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
    history_text = format_history(session_id, max_turns=3)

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

    docs = SEARCH_FNS[method](question, source_types=source_types, k=top_k, **filters)
    chunks = [{**_citation_from(doc), "text": doc.page_content} for doc in docs]
    applied_filters = {**filters, **({"source_types": source_types} if source_types else {})}

    if not docs:
        return {
            "answer": "INSUFFICIENT_CONTEXT: No relevant passages were retrieved.",
            "citations": [],
            "retrieved_chunks": [],
            "retrieval_method": method,
            "abstained": True,
            "applied_filters": applied_filters,
        }

    context = format_context(docs)
    if history_text:
        context = f"Conversation history:\n{history_text}\n\n{context}"

    rag_chain = chain or build_rag_chain()
    answer = rag_chain.invoke({"context": context, "question": question})
    abstained = answer.strip().upper().startswith("INSUFFICIENT_CONTEXT")
    citations = [] if abstained else [_citation_from(doc) for doc in docs if doc.metadata["document_id"] in answer]

    if session_id:
        add_turn(session_id, question, answer)

    return {
        "answer": answer,
        "citations": citations,
        "retrieved_chunks": chunks,
        "retrieval_method": method,
        "abstained": abstained,
        "applied_filters": applied_filters,
    }
