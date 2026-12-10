# Day 32 — Document Ingestion and ChromaDB Knowledge Base

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/config/settings.py` | Created | Loads `.env` settings, data paths, Chroma collection name, Gemini model IDs, and chunk parameters |
| `src/knowledgehub/ingestion/loaders.py` | Created / Updated | `load_documents()` (loads PDFs/TXT, normalises whitespace, attaches metadata via `load_metadata_map()`) |
| `src/knowledgehub/ingestion/metadata.py` | Created | `load_metadata_map()` and `validate_metadata()` for `document_metadata.json` |
| `src/knowledgehub/ingestion/chunking.py` | Created | `chunk_documents()` using `RecursiveCharacterTextSplitter` with deterministic `{document_id}-chunk-{idx:02d}` IDs |
| `src/knowledgehub/ingestion/embeddings.py` | Created | `get_embeddings()` wrapping `GoogleGenerativeAIEmbeddings` from `settings.py` |
| `src/knowledgehub/ingestion/indexer.py` | Created / Updated | `get_vector_store()` and `index_documents()` persisting chunks to ChromaDB using `get_embeddings()` |
| `src/knowledgehub/ingestion/__init__.py` | Created / Updated | Exports `load_documents`, `validate_metadata`, `chunk_documents`, `get_embeddings`, `get_vector_store`, `index_documents` |
| `scripts/ingest_all.py` | Created | CLI script to ingest all 19 PDFs and print sample retrieval per `source_type` |
| `notebooks/d32_01_document_loading.ipynb` | Created | Notebook experiment for loading and normalising documents |
| `notebooks/d32_02_chunking_experiments.ipynb` | Created | Notebook experiment comparing recursive chunk sizes and semantic chunking |
| `notebooks/d32_03_embeddings_and_chroma.ipynb` | Created | Notebook experiment creating and persisting a ChromaDB collection |
| `tests/unit/test_ingestion.py` | Created / Updated | Unit tests for 19-PDF loading, deterministic chunk IDs, and `validate_metadata()` |
| `tests/integration/test_chroma_ingestion.py` | Created | Integration test verifying 19-doc ingestion, no duplicate chunks on re-run, and fresh-store retrieval |

---

## 2. Basic Aims of Day 32

1. **Unified Corpus Loading:** Load all 19 synthetic PDFs (`policies`, `sops`, `historical_claims`) together while preserving source provenance.
2. **Normalisation & Metadata Validation:** Clean whitespace/blank lines and attach/validate required metadata (`document_id`, `source_type`, `title`, `version`, `department`, `access_level`, `page`).
3. **Chunking Experiments & Selection:** Compare chunking strategies in notebooks and promote the clean `RecursiveCharacterTextSplitter` pipeline into `src/knowledgehub/`.
4. **Persistent ChromaDB & Safe Re-Ingestion:** Store Gemini embeddings (`gemini-embedding-001`) in `storage/chroma_db/` under collection `knowledgehub_claims` with deterministic chunk IDs so re-running ingestion never creates duplicates.

---

## 3. How It Was Implemented

### A. Document Loading & Validation (`src/knowledgehub/ingestion/loaders.py`)
- `load_documents()` reads `data/metadata/document_metadata.json` to map each PDF filename to its metadata (`document_id`, `source_type`, `title`, `version`, `department`, `access_level`, and `created_date` for `HIST-*`).
- Uses `PyPDFLoader` for `.pdf` files (and `TextLoader` for `.txt`), strips blank lines/extra whitespace, and sets 1-based `page` numbers.
- `validate_metadata(docs)` checks that `page_content` is non-empty and all `REQUIRED_METADATA_FIELDS` (`document_id`, `source_type`, `title`, `version`, `department`, `access_level`) are present, returning `(valid_docs, errors)`.

### B. Chunking (`src/knowledgehub/ingestion/chunking.py`)
- `chunk_documents(docs, chunk_size, chunk_overlap)` splits documents using `RecursiveCharacterTextSplitter` (default `500` chars / `80` overlap from `settings.py`).
- Assigns sequential `chunk_index` and deterministic `chunk_id` (`{document_id}-chunk-{idx:02d}`) per `document_id`.

### C. Embeddings & Persistent Vector Store (`src/knowledgehub/ingestion/embeddings.py` & `indexer.py`)
- `get_embeddings()` in `embeddings.py` creates `GoogleGenerativeAIEmbeddings` from `settings.py`.
- `get_vector_store()` in `indexer.py` initializes persistent `Chroma` (`storage/chroma_db/`, collection `knowledgehub_claims`, cosine distance) using `get_embeddings()`.
- `index_documents()` loads, chunks, and upserts documents using `ids=[c.metadata["chunk_id"] for c in chunks]` (yielding `40` chunks across the `19` PDFs) so repeated runs overwrite/update in place without duplicating chunks.

---

## 4. Feature Updates & Additions

- **Kept `indexer.py` Minimal:** Intentionally kept `indexer.py` to `get_vector_store()` and `index_documents()` only (omitting extra `reindex_document` and `get_ingestion_report` helpers to keep the base code simple).
- **Standalone Metadata Validation:** Added `validate_metadata()` in `loaders.py` with unit test coverage in `tests/unit/test_ingestion.py` (`test_validate_metadata_rejects_missing_fields_and_empty_docs`) without complicating `index_documents()`.
- **Verification:** Verified via `scripts/ingest_all.py` (`40` chunks persisted) and `pytest` (`test_ingestion.py` + `test_chroma_ingestion.py`).
