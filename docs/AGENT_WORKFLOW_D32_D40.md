# KnowledgeHub — Agent Execution Workflow (Days 32–40)

This workflow defines how the AI assistant builds, verifies, and documents `src/knowledgehub/` incrementally from Day 32 through Day 40 based on `Questions/day_32.md`–`day_40.md`.

---

## Core Agent Operating Rules
1. **One Day at a Time:** Implement only the requested day; never jump ahead or add unrequested abstractions.
2. **Simple, Human-Readable Python:** Use plain functions, `with open(...)`, standard `for` loops, and minimal defensive boilerplate.
3. **Reuse, Never Duplicate:** FastAPI routes (`api/main.py`), LangGraph nodes (`workflows/`), and MCP tools (`mcp/`) must call the exact same underlying Python functions in `ingestion/`, `retrieval/`, `rag/`, `tools/`, and `services/`.
4. **Domain Guardrails:**
   - Decision support only (every claim routes to human review).
   - Coverage checks and repair estimates run in deterministic Python, never LLM guessing.
   - RAG answers cite only retrieved chunks and abstain (`INSUFFICIENT_CONTEXT:`) when evidence is missing.
5. **Verify After Every Step:** Run `.venv\Scripts\python.exe -m pytest` (or `uv run pytest`) after every code change before reporting completion.

---

## Day-by-Day Build & Verification Checklist

### `[x]` Day 32 — Ingestion & ChromaDB
- **Target `src/`:** `config/settings.py`, `ingestion/{loaders,metadata,chunking,embeddings,indexer}.py`
- **Verify:** `load_documents()` + `validate_metadata()` + `chunk_documents()` + `index_documents()` persist `40` chunks across `19` PDFs with zero duplicates on re-run.

### `[x]` Day 33 — Grounded RAG, Hybrid Search, Rerank & Eval
- **Target `src/`:** `retrieval/search.py`, `rag/chain.py`, `api/main.py`
- **Verify:** `dense`, `bm25`, `hybrid` (RRF `k=60`), `rerank` (`LLMListwiseRerank`), `answer_question()` citations + abstention, `evaluate_rag_d33.py`, and `POST /knowledge/query`.

### `[x]` Day 34 — Enterprise Filters & Session Memory
- **Target `src/`:** `memory/session.py`, `retrieval/filters.py`, `rag/chain.py`, `api/main.py`
- **Verify:** Fail-closed role filters (`claims_officer`, `claims_reviewer`, unknown → `[]`), 3-turn isolated `session_id` memory, `GET`/`DELETE /sessions/{session_id}`.

### `[x]` Day 35 — Gemini Function Calling & Three Claims Tools
- **Target `src/`:** `tools/claims.py`, `agents/claim_assistant.py`, `api/main.py`
- **Verify:** `get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate` pass `tool_test_cases.json`, `run_claim_assistant()` bounded loop + trace, `POST /claims/assist`.

### `[x]` Day 36 — LangGraph Claim Assessment Workflow
- **Build in `src/`:** `workflows/assessment.py`
  - Typed `ClaimAssessmentState` (`claim_id`, `claim`, `policy_result`, `retrieved_evidence`, `estimate`, `preliminary_report`, `missing_information`, `errors`, `status`).
  - 6 testable nodes: `load_claim`, `check_policy`, `retrieve_evidence`, `calculate_estimate`, `prepare_assessment`, `route_assessment`.
  - Conditional routing (`END` on missing claim, `needs_review`, `needs_information`, `ready_for_human_review`), recursion guard, `InMemorySaver`/checkpointing, and trace.
  - Expose `POST /claims/{claim_id}/preliminary-assessment` in `api/main.py`.
- **Verify:** Unit tests for all routes (`CLM-1004`, expired policy, missing evidence, `CLM-9999`) + `claim_workflow_scenarios.json`.

### `[x]` Day 37 — Specialists, Human Review & Memory Boundaries
- **Build in `src/`:** `agents/specialists.py`, `workflows/review.py`, `services/reviews.py`
  - Policy Specialist, Evidence Specialist, and Assessment Coordinator nodes.
  - `create_review_request` + LangGraph `interrupt()` / `Command(resume=...)` supporting `approve`, `override` (requires reason), and `request_more_information`.
  - Persist reviews & audit events (e.g., SQLite `storage/application.db`) keeping graph state, session memory, and long-term audit strictly separated.
  - Expose `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, `GET /cases/{case_id}/audit`.
- **Verify:** Pause/resume tests for all 3 reviewer actions + audit timeline verification.

### `[ ]` Day 38 — MCP Server, Client & Bounded Research
- **Build in `src/`:** `mcp/server.py`, `mcp/client.py`
  - Expose `get_claim_details`, `lookup_policy_coverage`, and `search_knowledge` using `MCPServer` (`mcp==2.3.0`) calling existing `tools/` and `retrieval/` functions.
  - Separate client script/helper for tool discovery, invocation, and `<= 5`-call bounded research with citations.
- **Verify:** Client discovers all 3 tools, results match direct service calls, role checks apply, call cap enforced.

### `[ ]` Day 39 — Reliability, Streaming & Google ADK POC
- **Build in `src/`:** `services/reliability.py`, `agents/adk_poc.py`, `api/main.py`
  - Explicit timeouts, `<= 2` transient retries (never retrying `CLAIM_NOT_FOUND` or `VALIDATION_ERROR`), idempotency keys on review creation, citation-only fallback when Gemini is unavailable.
  - Safe SSE progress event streaming (`claim_loaded`, `policy_checked`, `evidence_retrieved`, `estimate_calculated`, `specialists_completed`, `review_required`, `completed`/`failed`).
  - Small ADK comparison POC (`get_claim_details` + `search_knowledge`).
- **Verify:** Failure simulation tests (transient recovery, retry cap, idempotency, fallback, event order).

### `[ ]` Day 40 — Evaluation, Regression & Release Candidate
- **Build & Verify:**
  - Separate scorecards (retrieval, answers, tools, workflow, reliability).
  - Full regression suite + end-to-end `CLM-1004` walkthrough.
  - `Dockerfile`, `README.md` fresh-setup instructions, Chroma rebuild/backup guide, and final architecture summary.
