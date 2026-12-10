from langchain_core.documents import Document

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion import chunk_documents, load_documents, validate_metadata


def test_load_all_19_corpus_pdfs():
    docs = load_documents()
    assert len(docs) == 19
    for doc in docs:
        assert doc.metadata["document_id"]
        assert doc.metadata["source_type"] in {"policy", "sop", "historical_claim"}
        assert doc.metadata["title"]
        assert doc.metadata["access_level"] in {"shared", "claims_officer", "claims_reviewer"}
        assert doc.metadata["page"] == 1


def test_load_and_chunk_preserves_metadata_and_deterministic_ids():
    sample_pdf = get_settings().data_raw_dir / "historical_claims" / "HIST-001.pdf"
    docs = load_documents(file_paths=[sample_pdf])
    assert len(docs) == 1
    assert docs[0].metadata["access_level"] == "claims_reviewer"

    chunks = chunk_documents(docs, chunk_size=350, chunk_overlap=50)
    assert len(chunks) >= 2
    for idx, chunk in enumerate(chunks):
        assert chunk.metadata["chunk_id"] == f"HIST-001-chunk-{idx:02d}"
        assert chunk.metadata["document_id"] == "HIST-001"
        assert chunk.metadata["access_level"] == "claims_reviewer"


def test_validate_metadata_rejects_missing_fields_and_empty_docs():
    good = Document(
        page_content="Valid policy text",
        metadata={
            "source": "POL-001.pdf",
            "document_id": "POL-001",
            "source_type": "policy",
            "title": "Comprehensive Policy",
            "effective_date": "2025-01-01",
            "version": "1.0",
            "department": "motor_claims",
            "access_level": "claims_officer",
        },
    )
    missing_meta = Document(page_content="Missing fields", metadata={"source": "BAD-001.pdf"})
    empty_doc = Document(page_content="   ", metadata={"source": "EMPTY.pdf"})

    valid, errors = validate_metadata([good, missing_meta, empty_doc])
    assert len(valid) == 1
    assert len(errors) == 2
    assert errors[0]["source"] == "BAD-001.pdf"
    assert errors[1]["reason"] == "Empty document content"
