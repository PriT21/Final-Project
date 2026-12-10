import logging

from langchain_classic.retrievers.document_compressors import LLMListwiseRerank
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from rank_bm25 import BM25Okapi

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion import get_vector_store
from knowledgehub.retrieval.filters import build_chroma_filter

logger = logging.getLogger(__name__)


def similarity_search(question, source_types=None, k=8, **filters):
    where, allowed = build_chroma_filter(source_types=source_types, **filters)
    if not allowed:
        return []
    return get_vector_store().similarity_search(question, k=k, filter=where)


def keyword_search(question, source_types=None, k=8, **filters):
    where, allowed = build_chroma_filter(source_types=source_types, **filters)
    if not allowed:
        return []
    data = get_vector_store().get(where=where, include=["documents", "metadatas"])
    documents = [Document(page_content=text, metadata=meta) for text, meta in zip(data["documents"], data["metadatas"])]
    if not documents:
        return []

    bm25 = BM25Okapi([doc.page_content.lower().split() for doc in documents])
    scores = bm25.get_scores(question.lower().split())
    ranked_indexes = sorted(range(len(documents)), key=lambda idx: scores[idx], reverse=True)
    return [documents[idx] for idx in ranked_indexes[:k]]


def hybrid_search(question, source_types=None, k=8, **filters):
    pool_k = max(k, 8)
    dense_docs = similarity_search(question, source_types, pool_k, **filters) if filters else similarity_search(question, source_types, pool_k)
    bm25_docs = keyword_search(question, source_types, pool_k, **filters) if filters else keyword_search(question, source_types, pool_k)

    scores, docs_by_id = {}, {}
    for docs in (dense_docs, bm25_docs):
        for rank, doc in enumerate(docs, start=1):
            chunk_id = doc.metadata["chunk_id"]
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (60 + rank)
            docs_by_id[chunk_id] = doc

    return [docs_by_id[cid] for cid in sorted(scores, key=scores.get, reverse=True)[:k]]


def rerank_search(question, source_types=None, k=5, candidate_k=10, reranker=None, **filters):
    candidates = hybrid_search(question, source_types=source_types, k=max(k, candidate_k), **filters) if filters else hybrid_search(question, source_types=source_types, k=max(k, candidate_k))
    if not candidates:
        return []
    if reranker is None:
        cfg = get_settings()
        llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)
        reranker = LLMListwiseRerank.from_llm(llm, top_n=k)
    reranked = list(reranker.compress_documents(candidates, question))[:k]
    logger.info(
        "Rerank before=%s after=%s",
        [d.metadata["chunk_id"] for d in candidates[:k]],
        [d.metadata["chunk_id"] for d in reranked],
    )
    return reranked
