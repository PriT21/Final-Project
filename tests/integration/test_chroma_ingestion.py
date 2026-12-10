from dataclasses import replace
from pathlib import Path

from langchain_core.embeddings import Embeddings

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion import get_vector_store, index_documents


class _FakeEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(t) % 17 + 1), 1.0, 2.0, 3.0] for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text) % 17 + 1), 1.0, 2.0, 3.0]


def test_full_corpus_ingestion_no_duplicates_and_reopen(tmp_path: Path):
    test_settings = replace(get_settings(), chroma_persist_dir=tmp_path / "chroma_test")
    fake_emb = _FakeEmbeddings()

    first = index_documents(embedding_function=fake_emb, settings=test_settings)
    assert first["documents"] == 19
    total_chunks = first["total_chunks"]
    assert first["chunks_stored"] == total_chunks

    second = index_documents(embedding_function=fake_emb, settings=test_settings)
    assert second["total_chunks"] == total_chunks

    store = get_vector_store(test_settings, embedding_function=fake_emb)
    ids = store.get(include=[])["ids"]
    assert len(ids) == total_chunks
    hits = store.similarity_search("front bumper collision", k=1, filter={"source_type": "policy"})
    assert hits[0].metadata["source_type"] == "policy"
