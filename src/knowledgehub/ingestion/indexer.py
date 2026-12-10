from langchain_chroma import Chroma

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.ingestion.embeddings import get_embeddings
from knowledgehub.ingestion.loaders import load_documents


def get_vector_store(settings=None, embedding_function=None):
    cfg = settings or get_settings()
    cfg.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
    embeddings = embedding_function or get_embeddings(cfg)
    return Chroma(
        collection_name=cfg.chroma_collection_name,
        persist_directory=str(cfg.chroma_persist_dir),
        embedding_function=embeddings,
        collection_metadata={"hnsw:space": "cosine"},
    )


def index_documents(source_dir=None, file_paths=None, embedding_function=None, settings=None):
    cfg = settings or get_settings()
    docs = load_documents(source_dir, file_paths)
    chunks = chunk_documents(docs, cfg.chunk_size, cfg.chunk_overlap)
    store = get_vector_store(cfg, embedding_function=embedding_function)
    chunk_ids = []
    for c in chunks:
        chunk_ids.append(c.metadata["chunk_id"])
    store.add_documents(chunks, ids=chunk_ids)
    total_chunks = len(store.get(include=[])["ids"])
    return {"documents": len(docs), "chunks_stored": len(chunks), "total_chunks": total_chunks}
