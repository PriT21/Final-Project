from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from knowledgehub.config.settings import get_settings


def chunk_documents(
    docs: list[Document],
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Document]:
    cfg = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size if chunk_size is not None else cfg.chunk_size,
        chunk_overlap=chunk_overlap if chunk_overlap is not None else cfg.chunk_overlap,
    )
    chunks = splitter.split_documents(docs)

    counts: dict[str, int] = {}
    for chunk in chunks:
        doc_id = str(chunk.metadata["document_id"])
        idx = counts.get(doc_id, 0)
        counts[doc_id] = idx + 1
        chunk.metadata["chunk_index"] = idx
        chunk.metadata["chunk_id"] = f"{doc_id}-chunk-{idx:02d}"

    return chunks
 