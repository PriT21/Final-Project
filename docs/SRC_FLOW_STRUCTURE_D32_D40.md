# KnowledgeHub `src/` — Flow-Wise Structure (Days 32–40)

## End-to-End `src/` Data & Request Flow

```mermaid
flowchart LR
    D32["Day 32: ingestion/\n(loaders, metadata, chunking,\nembeddings, indexer)"] --> DB[("ChromaDB\nknowledgehub_claims")]
    DB --> D33["Day 33: retrieval/search.py\n(dense, bm25, hybrid RRF, rerank)"]
    D34F["Day 34: retrieval/filters.py\n(role & metadata filters)"] --> D33
    D34M["Day 34: memory/session.py\n(3-turn isolated history)"] --> RAG["Day 33-34: rag/chain.py\n(grounded citations & abstention)"]
    D33 --> RAG
    D35T["Day 35: tools/claims.py\n(claim, coverage, estimate)"] --> D35A["Day 35: agents/claim_assistant.py\n(bounded Gemini tool loop)"]
    D35T --> D36["Day 36: workflows/ (Planned)\n(LangGraph StateGraph + routing)"]
    D33 --> D36
    D36 --> D37["Day 37: specialists + review (Planned)\n(interrupt/resume + audit DB)"]
    D35T --> D38["Day 38: mcp/ (Planned)\n(MCPServer + Client)"]
    D33 --> D38
    D37 --> D39["Day 39: services/ (Planned)\n(retries, idempotency, streaming)"]
    RAG --> API["api/main.py\n(FastAPI Gateway)"]
    D35A --> API
    D36 --> API
    D37 --> API
    D39 --> API
```

---

## Day-by-Day `src/knowledgehub/` Breakdown

### Day 32 — Ingestion Pipeline (`[x] Done`)
- **Files:** `config/settings.py`, `ingestion/loaders.py`, `ingestion/metadata.py`, `ingestion/chunking.py`, `ingestion/embeddings.py`, `ingestion/indexer.py`
- **Flow:**
  1. `settings.py` loads `.env` config and paths.
  2. `loaders.py` loads the 19 PDFs (`PyPDFLoader`) and normalises whitespace.
  3. `metadata.py` maps `document_metadata.json` (`load_metadata_map`) and validates required fields (`validate_metadata`).
  4. `chunking.py` splits docs into deterministic `{document_id}-chunk-{idx:02d}` chunks.
  5. `embeddings.py` provides `get_embeddings()`, and `indexer.py` persists `40` chunks into ChromaDB (`knowledgehub_claims`).
- **API:** `GET /health`, `POST /ingestion/run`

### Day 33 — Retrieval, Reranking & Grounded RAG (`[x] Done`)
- **Files:** `retrieval/search.py`, `rag/chain.py`, `api/main.py`
- **Flow:**
  1. `search.py` exposes `similarity_search` (dense), `keyword_search` (BM25), `hybrid_search` (RRF `k=60`), and `rerank_search` (`LLMListwiseRerank` + before/after logs).
  2. `chain.py` builds `RAG_PROMPT | llm | StrOutputParser()` and `answer_question()`, citing only supplied chunks (`[doc_id, p.X]`) and abstaining (`INSUFFICIENT_CONTEXT:`) when context is missing.
- **API:** `POST /knowledge/search`, `POST /knowledge/search/{method}`, `POST /knowledge/query`, `POST /knowledge/query/{method}`

### Day 34 — Role Filters & Session Memory (`[x] Done`)
- **Files:** `retrieval/filters.py`, `memory/session.py`, `rag/chain.py`, `api/main.py`
- **Flow:**
  1. `filters.py` enforces fail-closed access (`claims_officer` → `shared` + `claims_officer`; `claims_reviewer` → adds `claims_reviewer`; missing/unknown → `[]`) before retrieval.
  2. `session.py` isolates conversation history by `session_id` with a 3-turn sliding window, and `chain.py` includes recent turns in prompt context.
- **API:** `GET /sessions/{session_id}`, `DELETE /sessions/{session_id}` (+ `role` & `department` fields on search/query)

### Day 35 — Deterministic Tools & Bounded Assistant (`[x] Done`)
- **Files:** `tools/claims.py`, `agents/claim_assistant.py`, `api/main.py`
- **Flow:**
  1. `claims.py` defines Pydantic schemas and 3 deterministic Python tools (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`) over `data/synthetic_db/`.
  2. `claim_assistant.py` runs `run_claim_assistant()` (`max_steps=5`), executing Gemini-proposed tool calls in Python, logging timing/status/error codes, and returning a preliminary assessment + `trace`.
- **API:** `POST /claims/assist`

---

### Day 36 — LangGraph Claim Assessment Workflow (`[x] Done`)
- **Files:** `src/knowledgehub/workflows/assessment.py`, `src/knowledgehub/workflows/__init__.py`, `src/knowledgehub/tools/claims.py`, `src/knowledgehub/api/main.py`
- **Flow:** Converts Day 33–35 tools into a `StateGraph` (`load_claim` → `check_policy` → `retrieve_evidence` → `calculate_estimate` → `prepare_assessment` → `route_assessment`) with conditional edges, `recursion_limit=12`, and `InMemorySaver` checkpoints.
- **API:** `POST /claims/{claim_id}/preliminary-assessment`

### Day 37 — Specialists, Human Review & Audit (`[x] Done`)
- **Files:** `src/knowledgehub/agents/specialists.py`, `src/knowledgehub/workflows/{specialist_graph,review}.py`, `src/knowledgehub/services/reviews.py`, `src/knowledgehub/api/main.py`
- **Flow:** Policy Specialist + Evidence Specialist + Coordinator → `interrupt()` pause for human decision (`approve`, `override`, `request_more_information`) → `Command(resume=...)` + audit trail in `storage/application.db`.
- **API:** `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, `GET /cases/{case_id}/audit`

### Day 38 — MCP Server & Client (`[ ] Planned`)
- **Files to add:** `src/knowledgehub/mcp/`
- **Flow:** Exposes `get_claim_details`, `lookup_policy_coverage`, and `search_knowledge` via `MCPServer` reusing `tools/` and `retrieval/`, plus a separate MCP client and `<= 5`-call bounded research flow.

### Day 39 — Reliability, Streaming & ADK POC (`[ ] Planned`)
- **Files to add:** `src/knowledgehub/services/` (timeouts, `<= 2` transient retries, idempotency, fallback, SSE streaming), `agents/` (small ADK POC)
- **Flow:** Wraps workflow/RAG calls with timeouts, retries, idempotency keys, citation-only fallback, and safe progress event streaming.

### Day 40 — Evaluation, Regression & Release Candidate (`[ ] Planned`)
- **Files to add:** Regression scorecards, `Dockerfile`, final architecture & setup docs
- **Flow:** Benchmarks retrieval, answers, tools, workflow, and reliability end-to-end (including `CLM-1004` full lifecycle).
