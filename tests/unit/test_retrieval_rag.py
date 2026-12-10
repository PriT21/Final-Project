from fastapi.testclient import TestClient
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

import knowledgehub.api.main as api_main
import knowledgehub.rag.chain as rag_chain
import knowledgehub.retrieval.search as search_mod
from knowledgehub.rag import answer_question
from knowledgehub.retrieval import hybrid_search, rerank_search


def _doc(chunk_id: str, doc_id: str, text: str) -> Document:
    return Document(
        page_content=text,
        metadata={"chunk_id": chunk_id, "document_id": doc_id, "source_type": "policy", "page": 1},
    )


def test_hybrid_search_deduplicates_and_merges(monkeypatch):
    d1 = _doc("POL-001-chunk-00", "POL-001", "Own damage cover")
    d2 = _doc("POL-002-chunk-00", "POL-002", "Third party only")
    d3 = _doc("SOP-001-chunk-00", "SOP-001", "Claim registration")

    monkeypatch.setattr(search_mod, "get_vector_retriever", lambda where=None, k=8: RunnableLambda(lambda _: [d1, d2]))
    monkeypatch.setattr(search_mod, "get_bm25_retriever", lambda where=None, k=8: RunnableLambda(lambda _: [d2, d3]))

    fused = hybrid_search("third party", k=5)
    ids = [d.metadata["chunk_id"] for d in fused]
    assert len(ids) == len(set(ids)) == 3
    assert ids[0] == "POL-002-chunk-00"


def test_answer_question_abstains_when_no_chunks(monkeypatch):
    monkeypatch.setitem(rag_chain.SEARCH_FNS, "hybrid", lambda *args, **kwargs: [])
    res = answer_question("What is the EV towing limit?")
    assert res["abstained"] is True
    assert res["citations"] == []
    assert res["retrieved_chunks"] == []


def test_answer_question_cites_supplied_chunks_only(monkeypatch):
    sample_docs = [_doc("POL-002-chunk-00", "POL-002", "Does not cover own-vehicle damage.")]
    monkeypatch.setitem(rag_chain.SEARCH_FNS, "hybrid", lambda *args, **kwargs: sample_docs)
    fake_chain = RunnableLambda(lambda _: "Third-party-only excludes own-vehicle damage [POL-002, p.1].")

    res = answer_question("Does TPO cover own car?", chain=fake_chain)
    assert res["abstained"] is False
    assert res["retrieval_method"] == "hybrid"
    assert len(res["citations"]) == 1
    assert res["citations"][0]["document_id"] == "POL-002"


def test_post_knowledge_query_endpoint(monkeypatch):
    monkeypatch.setattr(
        api_main,
        "answer_question",
        lambda question, source_types=None, top_k=5: {
            "answer": "Grounded test answer [POL-001, p.1].",
            "citations": [{"document_id": "POL-001", "source_type": "policy", "page": 1, "chunk_id": "POL-001-chunk-00"}],
            "retrieved_chunks": [],
            "retrieval_method": "hybrid",
            "abstained": False,
        },
    )
    client = TestClient(api_main.app)
    resp = client.post("/knowledge/query", json={"question": "What is covered?", "top_k": 5, "session_id": "s1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["abstained"] is False
    assert body["citations"][0]["document_id"] == "POL-001"


def test_rerank_search_reorders_hybrid_candidates(monkeypatch):
    d1 = _doc("HIST-002-chunk-01", "HIST-002", "Historical claim")
    d2 = _doc("SOP-004-chunk-00", "SOP-004", "Repair estimate validation")
    monkeypatch.setattr(search_mod, "hybrid_search", lambda q, source_types=None, k=10: [d1, d2])

    class FakeReranker:
        def compress_documents(self, docs, query):
            return [docs[1], docs[0]]

    reranked = rerank_search("validate repair estimate", k=2, reranker=FakeReranker())
    assert [d.metadata["chunk_id"] for d in reranked] == ["SOP-004-chunk-00", "HIST-002-chunk-01"]
