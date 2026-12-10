# KnowledgeHub `src/` — Day-by-Day Guide (Days 32–37)

## Overview Table (Implemented in `src/`)

| Day | Topic | Status | `src/knowledgehub/` Modules | FastAPI Endpoints |
|---|---|---|---|---|
| **32** | Document Ingestion & ChromaDB | **Done** | `config/settings.py`, `ingestion/{loaders,metadata,chunking,embeddings,indexer}.py` | `GET /health`, `POST /ingestion/run` |
| **33** | Grounded RAG, Hybrid Search, Rerank & Eval | **Done** | `retrieval/search.py`, `rag/chain.py` | `POST /knowledge/search`, `/knowledge/search/{method}`, `/knowledge/query`, `/knowledge/query/{method}` |
| **34** | Enterprise Filters & Session Memory | **Done** | `memory/session.py`, `retrieval/filters.py`, `rag/chain.py` | `GET /sessions/{session_id}`, `DELETE /sessions/{session_id}` (+ `role`, `department` filters) |
| **35** | Gemini Function Calling & Claims Tools | **Done** | `tools/claims.py`, `agents/claim_assistant.py` | `POST /claims/assist` |
| **36** | LangGraph Claim Assessment Workflow | **Done** | `workflows/assessment.py`, `tools/claims.py` | `POST /claims/{claim_id}/preliminary-assessment` |
| **37** | Specialists, Human Review & Audit | **Done** | `agents/specialists.py`, `workflows/{specialist_graph,review}.py`, `services/reviews.py` | `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, `GET /cases/{case_id}/audit` |

---

## Day 32 — Document Ingestion and ChromaDB Knowledge Base

### What the Day 32 Question Asks
- Load the 19 synthetic corpus PDFs (`6` policies, `5` SOPs, `8` historical claim summaries) while preserving provenance.
- Normalise text and attach/validate required metadata (`document_id`, `source_type`, `title`, `version`, `department`, `access_level`, `page`).
- Chunk documents with deterministic IDs (`{document_id}-chunk-{idx:02d}`), embed them with Gemini, and persist them in ChromaDB (`knowledgehub_claims`) so re-ingestion never creates duplicate chunks.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/config/settings.py` (`Settings`, `get_settings()`)**
   - Reads `.env` and builds a single frozen `Settings` dataclass containing `project_root`, `data_raw_dir`, `data_synthetic_db_dir`, `data_evaluation_dir`, `chroma_persist_dir` (`storage/chroma_db`), `chroma_collection_name` (`knowledgehub_claims`), `gemini_api_key`, `gemini_model`, `gemini_embedding_model` (`gemini-embedding-001`), `chunk_size` (`500`), and `chunk_overlap` (`80`).
2. **`src/knowledgehub/ingestion/loaders.py` (`load_documents()`, `validate_metadata()`)**
   - `load_documents()` maps each PDF filename against `data/metadata/document_metadata.json`, loads pages with `PyPDFLoader` (or `TextLoader` for `.txt`), strips blank lines/extra whitespace, and sets 1-based `page` numbers.
   - `validate_metadata(docs)` checks that `page_content` is non-empty and all `REQUIRED_METADATA_FIELDS` (`document_id`, `source_type`, `title`, `version`, `department`, `access_level`) are populated, returning `(valid_docs, errors)`.

   ```python
   def load_documents(source_dir=None, file_paths=None):
       cfg = get_settings()
       meta_path = cfg.project_root / "data" / "metadata" / "document_metadata.json"
       meta_by_name = {
           Path(row["file_pdf"]).name: {
               k: v for k, v in row.items()
               if k not in {"file_pdf", "file_txt_mirror"} and v is not None
           }
           for row in json.loads(meta_path.read_text(encoding="utf-8"))
       }

       base = Path(source_dir) if source_dir else cfg.data_raw_dir
       paths = [Path(p) for p in file_paths] if file_paths else sorted(base.rglob("*.pdf"))

       docs = []
       for path in paths:
           loader = PyPDFLoader(str(path)) if path.suffix.lower() == ".pdf" else TextLoader(str(path), encoding="utf-8")
           for doc in loader.load():
               meta = {"source": path.name, "page": doc.metadata.get("page", 0) + 1}
               meta.update(meta_by_name.get(path.name, {}))
               doc.page_content = "\n".join(line.strip() for line in doc.page_content.splitlines() if line.strip())
               doc.metadata = meta
               docs.append(doc)
       return docs
   ```
   - **How `load_documents()` works:** It first builds a filename → metadata lookup (`meta_by_name`) from `document_metadata.json`, loops over all `.pdf` files (or given `file_paths`), extracts text per page, normalises whitespace, and attaches the metadata dictionary to each `Document`.

   ```python
   REQUIRED_METADATA_FIELDS = ("document_id", "source_type", "title", "version", "department", "access_level")

   def validate_metadata(docs):
       valid, errors = [], []
       for doc in docs:
           meta = doc.metadata
           source = meta.get("source", meta.get("document_id", "unknown"))
           if not doc.page_content.strip():
               errors.append({"source": source, "reason": "Empty document content"})
               continue

           missing = [field for field in REQUIRED_METADATA_FIELDS if not meta.get(field)]
           if missing:
               errors.append({"source": source, "reason": f"Missing metadata: {', '.join(missing)}"})
               continue
           valid.append(doc)
       return valid, errors
   ```
   - **How `validate_metadata()` works:** It rejects empty documents and any document missing a required metadata field, recording `{"source": ..., "reason": ...}` in `errors` rather than inventing missing values.
3. **`src/knowledgehub/ingestion/chunking.py` (`chunk_documents()`)**
   - Splits loaded documents using LangChain's `RecursiveCharacterTextSplitter` and assigns `chunk_index` and deterministic `chunk_id` (`{document_id}-chunk-{idx:02d}`) per document.
4. **`src/knowledgehub/ingestion/embeddings.py` (`get_embeddings()`)**
   - Returns `GoogleGenerativeAIEmbeddings(model=cfg.gemini_embedding_model, google_api_key=cfg.gemini_api_key)`.
5. **`src/knowledgehub/ingestion/indexer.py` (`get_vector_store()`, `index_documents()`)**
   - `get_vector_store()` opens persistent `Chroma` (`storage/chroma_db/`, cosine distance) using `get_embeddings()`.
   - `index_documents()` runs `load_documents()` → `chunk_documents()` → `store.add_documents(chunks, ids=...)` (storing `40` chunks across `19` PDFs). Re-running overwrites matching deterministic IDs instead of duplicating chunks.

### Why It Was Built This Way
- Moving `get_embeddings()` into `embeddings.py` keeps `indexer.py` focused strictly on ChromaDB persistence.
- Keeping `indexer.py` to just `get_vector_store()` and `index_documents()` avoids extra boilerplate (`reindex_document` / `get_ingestion_report` were omitted to keep base code simple).
- Verified via `scripts/ingest_all.py`, `tests/unit/test_ingestion.py`, and `tests/integration/test_chroma_ingestion.py`.

---

## Day 33 — Grounded RAG, Hybrid Search, Reranking & Evaluation

### What the Day 33 Question Asks
- Build baseline dense RAG over Day 32's ChromaDB returning `answer`, `citations`, `retrieved_chunks`, and `abstained`.
- Prompt Gemini to answer only from supplied context, cite `[doc_id, p.X]`, treat `historical_claim` passages as examples only, and abstain (`INSUFFICIENT_CONTEXT:`) when evidence is missing.
- Add BM25 keyword search + Reciprocal Rank Fusion (`k=60`, deduplicated by `chunk_id`) + reranking with before/after ranking logs.
- Evaluate all 4 retrieval modes (`dense`, `bm25`, `hybrid`, `rerank`) on 20 golden questions and expose `POST /knowledge/query`.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/retrieval/search.py`**
   - `similarity_search(question, source_types=None, k=8, **filters)`: Dense vector search on ChromaDB.
   - `keyword_search(question, source_types=None, k=8, **filters)`: Fetches matching chunks from ChromaDB and ranks them with `BM25Okapi`.
   - `hybrid_search(question, source_types=None, k=8, **filters)`: Combines `similarity_search` and `keyword_search` via RRF (`1.0 / (60 + rank)`), deduplicating by `chunk_id`.
   - `rerank_search(question, source_types=None, k=5, candidate_k=10, reranker=None, **filters)`: Pulls candidates from `hybrid_search`, reranks them with `LLMListwiseRerank.from_llm(llm, top_n=k)`, and logs `before` and `after` chunk IDs via `logger.info`.
2. **`src/knowledgehub/rag/chain.py`**
   - `SYSTEM_PROMPT` & `RAG_PROMPT`: Enforce context-only answers, inline `[POL-001, p.1]` citations, non-binding `historical_claim` handling, and `INSUFFICIENT_CONTEXT:` abstention.
   - `build_rag_chain()`: `RAG_PROMPT | ChatGoogleGenerativeAI(temperature=0) | StrOutputParser()`.
   - `answer_question(...)`: Dispatches to `SEARCH_FNS[method]` (`dense`, `bm25`, `hybrid`, `rerank`), abstains immediately if 0 chunks are returned, invokes `rag_chain`, and extracts `citations` strictly from chunks passed to Gemini.
3. **`src/knowledgehub/api/main.py` & `tests/evaluation/evaluate_rag_d33.py`**
   - Exposes `POST /knowledge/search`, `POST /knowledge/search/{method}`, `POST /knowledge/query`, and `POST /knowledge/query/{method}`.
   - `evaluate_rag_d33.py` evaluates `dense`, `bm25`, `hybrid`, and `rerank` against `data/evaluation/rag_golden_questions.json` (`Recall@5`, `MRR`, latency, citation validity, abstention accuracy, fact coverage).

### Why It Was Built This Way
- Exposing both `/knowledge/search` and `/knowledge/query` separates retrieval debugging from LLM generation.
- `rerank_search()` uses `LLMListwiseRerank` because `huggingface.co` is unreachable on this network, while keeping the same reranking interface and before/after logging.
- Verified via `tests/unit/test_retrieval_rag.py`, `tests/integration/test_rag_api.py`, and `evaluate_rag_d33.py` (`dense` Recall@5 `0.972`/MRR `0.866`, `bm25` `0.889`/`0.704`, `hybrid` `0.917`/`0.889`, `rerank` `0.944`/`0.963`).

---

## Day 34 — Enterprise Filters & Session Memory

### What the Day 34 Question Asks
- Enforce role-based and metadata filters (`source_type`, `department`, `version`, `effective_date`, `access_level`) before context reaches Gemini, failing closed on missing/unknown roles.
- Maintain session-isolated conversation memory by `session_id` so Session B cannot read Session A's history.
- Return `applied_filters` for debugging.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/memory/session.py`**
   - Uses a plain dictionary `_SESSIONS: dict[str, list[dict[str, str]]]` keyed by `session_id` so sessions never mix.
   - `add_turn(session_id, question, answer)` appends `"human"` and `"ai"` messages.
   - `get_recent_messages(session_id, max_turns=3)` and `format_history(session_id, max_turns=3)` keep a 3-turn sliding window (`6` messages) formatted as `"User: ...\nAssistant: ..."`.
   - `clear_session(session_id)` deletes only that session's entries.
2. **`src/knowledgehub/retrieval/filters.py`**
   - `ROLE_ACCESS` maps `"claims_officer"` → `["shared", "claims_officer"]` and `"claims_reviewer"` → `["shared", "claims_officer", "claims_reviewer"]`.
   - `allowed_access_levels(role)` returns `[]` for `None` or unknown roles (fail closed).
   - `build_chroma_filter(...)` returns `(where_dict, allowed)`. When `allowed` is `False`, `similarity_search` and `keyword_search` immediately return `[]`.
3. **`src/knowledgehub/rag/chain.py` & `src/knowledgehub/api/main.py`**
   - `answer_question()` accepts `session_id`, `role`, `department`, `version`, `effective_date`, and `enforce_role`, prepends `history_text` to `context` when `session_id` has prior turns, saves the new turn, and returns `applied_filters`.
   - `api/main.py` adds `role` and `department` to search/query requests and exposes `GET /sessions/{session_id}` and `DELETE /sessions/{session_id}`.

### Why It Was Built This Way
- Query rewriting and the knowledge graph were intentionally removed per your preference to keep Day 34 focused, simple, and centered on session memory and fail-closed filters.
- A plain dict in `session.py` avoids LangChain deprecation warnings and keeps session isolation explicit.
- Verified via `tests/unit/test_day34_memory_filters_graph.py`.

---

## Day 35 — Gemini Function Calling & Three Claims Tools

### What the Day 35 Question Asks
- Implement three deterministic Python tools (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`) with Pydantic schemas and structured error codes.
- Bind the tools to Gemini in a bounded tool-calling loop where the application validates and executes calls, logs each step (without secrets), and labels assessments preliminary.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/tools/claims.py`**
   - **Pydantic Schemas:** `ClaimDetailsInput`, `PolicyCoverageInput`, `RepairEstimateInput`.
   - **`get_claim_details(claim_id)`:** Reads `data/synthetic_db/claims.json`; returns authoritative claim fields (`claim_id`, `policy_number`, `incident_date`, `status`, `vehicle_type`, `damage_type`, `severity`, `reported_description`, `stored_estimate`) or `{"ok": False, "error_code": "CLAIM_NOT_FOUND"}`.
   - **`lookup_policy_coverage(policy_number, incident_date, damage_type)`:** Reads `data/synthetic_db/policies.json`; validates ISO dates (`INVALID_DATE`); applies deterministic rules (`CANCEL-001`, `PERIOD-001`, `TP-OWN-001`, `WEAR-001`, `THEFT-001`, `FIRE-001`, `OD-ACC-001`), returning `coverage_result` (`not_covered` or `needs_review`), clauses, exclusions checked, and explanation.
   - **`calculate_repair_estimate(damage_type, vehicle_type, severity)`:** Reads `data/synthetic_db/rate_card.json`; rejects unknown inputs (`VALIDATION_ERROR`); computes deterministic `line_items`, `parts`, `labour`, `tax`, `total`, `currency`, and `assumptions`.
   - Registers all three in `TOOLS` via `StructuredTool.from_function(..., args_schema=...)`.
2. **`src/knowledgehub/agents/claim_assistant.py` (`run_claim_assistant()`)**
   - Binds `TOOLS` to Gemini (`llm.bind_tools(TOOLS)`), runs up to `max_steps=5`, executes requested tools in Python, logs `tool`, `args`, `status`, `duration_ms`, and `error_code`, feeds `ToolMessage` results back to Gemini, and returns `{"answer": ..., "trace": ..., "steps": ...}`.
3. **`src/knowledgehub/api/main.py`**
   - Exposes `POST /claims/assist` (`ClaimAssistRequest` with `question` and `max_steps=5`).

### Why It Was Built This Way
- Coverage and repair math run in plain deterministic Python (`with open(...)`, `for` loops, `if/elif/else`) rather than LLM guessing, so identical inputs always yield identical outputs.
- Verified via `tests/unit/test_day35_tools.py` (all 7 cases in `data/evaluation/tool_test_cases.json`, invalid date handling, and bounded loop trace) and live `CLM-1004` / `CLM-9999` demo runs (`15 passed` in `uv run pytest`).

---

## Day 36 — LangGraph Claim Assessment Workflow

### What the Day 36 Question Asks
- Convert the separate Day 33–35 tools and RAG search into a controlled LangGraph `StateGraph` with typed state (`claim_id`, `claim`, `policy_result`, `retrieved_evidence`, `estimate`, `preliminary_report`, `missing_information`, `errors`, `status`).
- Implement 6 separately testable nodes (`load_claim`, `check_policy`, `retrieve_evidence`, `calculate_estimate`, `prepare_assessment`, `route_assessment`), deterministic conditional routing, recursion guard, checkpointing, and execution trace.
- Expose `POST /claims/{claim_id}/preliminary-assessment`.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/workflows/assessment.py`**
   - **`ClaimAssessmentState`:** `TypedDict` using `Annotated[list[...], operator.add]` reducers for `errors` and `trace`.
   - **6 Nodes:** `load_claim` (calls `get_claim_details()` and extracts mandatory missing evidence) → `check_policy` (`lookup_policy_coverage()`) → `retrieve_evidence` (`hybrid_search()` with `role` filter) → `calculate_estimate` (`calculate_repair_estimate()`) → `prepare_assessment` (structured report) → `route_assessment` (`needs_review`, `needs_information`, or `ready_for_human_review`).
   - **`build_assessment_graph()` & `run_preliminary_assessment()`:** Compiles the `StateGraph` with `InMemorySaver()` checkpointing and `recursion_limit=12`, exiting early on `CLAIM_NOT_FOUND`.
2. **`src/knowledgehub/tools/claims.py` & `src/knowledgehub/api/main.py`**
   - Updated `get_claim_details()` to include `evidence_present` and `evidence_missing`.
   - Exposed `POST /claims/{claim_id}/preliminary-assessment` in `api/main.py`.

### Why It Was Built This Way
- All routing uses deterministic state checks rather than free-form LLM text, ensuring expired policies (`CLM-1005`) route to `needs_review`, missing mandatory photos (`CLM-1003`) route to `needs_information`, and unknown claims (`CLM-9999`) exit immediately.
- Verified via `tests/unit/test_day36_workflow.py` (`20 passed` across the full `pytest` suite).

---

## Day 37 — Specialist Agents, Human Review & Memory Boundaries

### What the Day 37 Question Asks
- Separate **Policy Specialist**, **Evidence Specialist**, and **Assessment Coordinator** with explicit state and routing.
- Pause the workflow after preliminary assessment using LangGraph `interrupt()` + checkpointing, then resume on `approve`, `override` (requires reason), or `request_more_information`.
- Preserve `ai_recommendation` separately from `human_decision`, record an audit trail, and expose `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, and `GET /cases/{case_id}/audit`.

### What Was Built in `src/` & How It Works
1. **`src/knowledgehub/agents/specialists.py` & `src/knowledgehub/workflows/specialist_graph.py`**
   - `policy_specialist()` and `evidence_specialist()` use LangChain `ChatPromptTemplate | ChatGoogleGenerativeAI | StrOutputParser()`, returning `{**state, ...}`.
   - `specialist_graph.py` defines `SpecialistState`, `supervisor_node`, and `build_specialist_graph()`.
2. **`src/knowledgehub/services/reviews.py` & `src/knowledgehub/workflows/review.py`**
   - `reviews.py` persists `reviews` and `audit_events` in `storage/application.db`.
   - `submit_for_review()` pauses at `interrupt()` (`InMemorySaver`); `decide_review()` validates the decision/reason and resumes via `Command(resume=...)`.
3. **`src/knowledgehub/api/main.py`**
   - Exposes `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, and `GET /cases/{case_id}/audit`.

### Why It Was Built This Way
- Keeping graph state (`InMemorySaver`), session history (`memory/session.py`), and long-term SQLite audit records (`storage/application.db`) separate prevents cross-session leaks and preserves immutable audit history.
- Verified via `tests/unit/test_day37_review.py` (**24 passed** across the full `pytest` suite).
