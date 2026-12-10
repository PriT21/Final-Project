import logging

from langchain_classic.retrievers import EnsembleRetriever
from langchain_classic.retrievers.document_compressors import LLMListwiseRerank
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion import get_vector_store
from knowledgehub.retrieval.filters import build_chroma_filter

logger = logging.getLogger(__name__)


def get_vector_retriever(where=None, k=8):
    search_kwargs = {"k": k}
    if where:
        search_kwargs["filter"] = where
    return get_vector_store().as_retriever(search_kwargs=search_kwargs)


def get_bm25_retriever(where=None, k=8):
    data = get_vector_store().get(where=where, include=["documents", "metadatas"])
    documents = []
    for text, meta in zip(data["documents"], data["metadatas"]):
        documents.append(Document(page_content=text, metadata=meta))
    if not documents:
        return None
    bm25_retriever = BM25Retriever.from_documents(documents)
    bm25_retriever.k = k
    return bm25_retriever


def similarity_search(question, source_types=None, k=8, **filters):
    where, allowed = build_chroma_filter(source_types=source_types, **filters)
    if not allowed:
        return []
    return get_vector_retriever(where=where, k=k).invoke(question)


def keyword_search(question, source_types=None, k=8, **filters):
    where, allowed = build_chroma_filter(source_types=source_types, **filters)
    if not allowed:
        return []
    bm25_retriever = get_bm25_retriever(where=where, k=k)
    if bm25_retriever is None:
        return []
    return bm25_retriever.invoke(question)


def hybrid_search(question, source_types=None, k=8, **filters):
    where, allowed = build_chroma_filter(source_types=source_types, **filters)
    if not allowed:
        return []
    pool_k = max(k, 8)
    bm25_retriever = get_bm25_retriever(where=where, k=pool_k)
    vector_retriever = get_vector_retriever(where=where, k=pool_k)
    if bm25_retriever is None:
        return []

    hybrid_retriever = EnsembleRetriever(
        retrievers=[bm25_retriever, vector_retriever],
        weights=[0.4, 0.6],
    )
    return hybrid_retriever.invoke(question)[:k]


def rerank_search(question, source_types=None, k=5, candidate_k=10, reranker=None, **filters):
    candidates = hybrid_search(question, source_types=source_types, k=max(k, candidate_k), **filters)
    if not candidates:
        return []
    if reranker is None:
        cfg = get_settings()
        llm = ChatGoogleGenerativeAI(model=cfg.gemini_model, google_api_key=cfg.gemini_api_key, temperature=0)
        reranker = LLMListwiseRerank.from_llm(llm, top_n=k)
    reranked = list(reranker.compress_documents(candidates, question))[:k]
    before_ids = []
    for d in candidates[:k]:
        before_ids.append(d.metadata["chunk_id"])
    after_ids = []
    for d in reranked:
        after_ids.append(d.metadata["chunk_id"])
    logger.info("Rerank before=%s after=%s", before_ids, after_ids)
    return reranked
