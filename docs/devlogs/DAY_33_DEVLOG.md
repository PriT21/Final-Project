# Day 33 — Grounded RAG, Hybrid Search, Reranking and Evaluation

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/retrieval/search.py` | Created / Updated | `similarity_search` (dense), `keyword_search` (BM25), `hybrid_search` (RRF `k=60`), and `rerank_search` (`LLMListwiseRerank` + before/after logging) |
| `src/knowledgehub/retrieval/__init__.py` | Created / Updated | Exported `similarity_search`, `keyword_search`, `hybrid_search`, `rerank_search` |
| `src/knowledgehub/rag/chain.py` | Created / Updated | `SYSTEM_PROMPT`, `RAG_PROMPT`, `format_context()`, `build_rag_chain()`, and `answer_question()` with inline citations and `INSUFFICIENT_CONTEXT:` abstention |
| `src/knowledgehub/rag/__init__.py` | Created | Exported `answer_question` and `build_rag_chain` |
| `src/knowledgehub/api/main.py` | Created / Updated | Exposed `GET /health`, `POST /ingestion/run`, `POST /knowledge/search`, `POST /knowledge/query`, and `/{method}` routes (`dense`, `bm25`, `hybrid`, `rerank`) |
| `notebooks/d33_01_baseline_rag.ipynb` | Created | Assignment 33.1 notebook using `vectorstore.as_retriever()` + LCEL `RunnableParallel` / `RunnablePassthrough` |
| `notebooks/d33_02_hybrid_retrieval_rrf.ipynb` | Created | Assignment 33.2 notebook using `BM25Retriever` + `EnsembleRetriever` (RRF) across 5 queries |
| `notebooks/d33_03_rerank_and_evaluate.ipynb` | Created | Assignment 33.3 notebook using `ContextualCompressionRetriever` + `LLMListwiseRerank` and 20-question evaluation |
| `tests/evaluation/evaluate_rag_d33.py` | Created / Updated | Evaluates all 4 retrieval methods (`Recall@5`, `MRR`, latency) and grounded answers over `data/evaluation/rag_golden_questions.json` |
| `tests/unit/test_retrieval_rag.py` | Created / Updated | Unit tests for RRF deduplication, abstention, citations, `/knowledge/query`, and `rerank_search()` |
| `tests/integration/test_rag_api.py` | Created | Integration test for `keyword_search` and `hybrid_search` over persisted ChromaDB |

---

## 2. Basic Aims of Day 33

1. **Grounded RAG Answering:** Answer policy, SOP, and historical-case questions strictly from retrieved ChromaDB chunks, citing `[doc_id, p.X]` and abstaining with `INSUFFICIENT_CONTEXT:` when evidence is missing.
2. **Hybrid Retrieval + RRF:** Combine semantic dense search (`Chroma`) with keyword search (`BM25`) using Reciprocal Rank Fusion (`k=60`) and deduplication by `chunk_id`.
3. **Reranking:** Reorder fused candidates with a reranker (`LLMListwiseRerank` in `src/` and `ContextualCompressionRetriever` in notebooks) and log before/after rankings.
4. **Evaluation & API:** Benchmark all four retrieval methods (`dense`, `bm25`, `hybrid`, `rerank`) on 20 golden questions and expose `POST /knowledge/query`.

---

## 3. How It Was Implemented

### A. Retrieval & Reranking (`src/knowledgehub/retrieval/search.py`)
- `similarity_search()` queries persisted ChromaDB (`knowledgehub_claims`).
- `keyword_search()` fetches matching chunks from ChromaDB and scores them with `BM25Okapi`.
- `hybrid_search()` fuses `dense` and `bm25` rankings using `1.0 / (60 + rank)`, deduplicating by `chunk_id`.
- `rerank_search()` pulls candidates from `hybrid_search()`, reranks them via `LLMListwiseRerank.from_llm(llm, top_n=k)` (selected because `huggingface.co` is offline in this environment), and logs `before` and `after` chunk IDs.

### B. Grounded RAG Chain (`src/knowledgehub/rag/chain.py`)
- `SYSTEM_PROMPT` instructs Gemini to answer only from supplied context, cite inline `[POL-001, p.1]`, treat `historical_claim` chunks as past examples only, and start with `INSUFFICIENT_CONTEXT:` when evidence is absent.
- `answer_question()` supports `method` in `{"dense", "bm25", "hybrid", "rerank"}`, abstains immediately if 0 chunks are retrieved, and extracts `citations` strictly from chunks passed to Gemini.

### C. Notebooks & Evaluation
- Built three standalone notebooks (`d33_01_baseline_rag.ipynb`, `d33_02_hybrid_retrieval_rrf.ipynb`, `d33_03_rerank_and_evaluate.ipynb`) using LangChain's built-in retrievers (`as_retriever`, `BM25Retriever`, `EnsembleRetriever`, `ContextualCompressionRetriever`) and simplified `d33_03` with `score_retrieval()`.
- Measured on the 20 golden questions (`18` answerable, `2` unanswerable) in `d33_03_rerank_and_evaluate.ipynb`:
  - `dense`: `Recall@5 = 0.972`, `MRR = 0.866`
  - `bm25`: `Recall@5 = 0.861`, `MRR = 0.653`
  - `hybrid_rrf`: `Recall@5 = 0.889`, `MRR = 0.789`
  - `hybrid_rerank`: `Recall@5 = 0.944`, `MRR = 0.931`
  - Grounded answer quality (`hybrid_rrf + listwise_rerank`): `citation_validity = 0.95`, `abstention_accuracy = 0.95`, `fact_coverage = 0.824`.

---

## 4. Feature Updates & Additions

- **FastAPI Retrieval & Query Routes (`src/knowledgehub/api/main.py`):** Added `POST /knowledge/search` (retrieval-only debugging), `POST /knowledge/search/{method}`, and `POST /knowledge/query/{method}` (`dense`, `bm25`, `hybrid`, `rerank`) alongside `POST /knowledge/query`.
- **4-Way Evaluation Support (`tests/evaluation/evaluate_rag_d33.py`):** Added `rerank_search` to `evaluate_retrieval()` so all four Day 33 configurations are benchmarked together.
- **Rerank Logging & Tests:** Added `logger.info` before/after ranking logs in `rerank_search()` and unit test `test_rerank_search_reorders_hybrid_candidates` in `tests/unit/test_retrieval_rag.py`.
