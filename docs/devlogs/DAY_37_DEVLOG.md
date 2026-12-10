# Day 37 — Specialist Agents, Human Review and Memory Boundaries

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/agents/specialists.py` | Created | LangChain specialist node functions (`policy_specialist`, `evidence_specialist`, `assessment_coordinator`) returning `{**state, ...}` |
| `src/knowledgehub/workflows/specialist_graph.py` | Created | `SpecialistState`, `supervisor_node`, and `build_specialist_graph()` wiring the specialist `StateGraph` |
| `src/knowledgehub/services/reviews.py` | Created | SQLite persistence in `storage/application.db` (`create_review_request`, `get_review`, `record_review_decision`, `get_case_audit`) |
| `src/knowledgehub/workflows/review.py` | Created | `HumanReviewState`, `build_review_graph()` with `InMemorySaver` + `interrupt()`, `submit_for_review()`, and `decide_review()` |
| `src/knowledgehub/retrieval/search.py` | Updated | Simplified to `get_vector_retriever()`, `get_bm25_retriever()`, and `EnsembleRetriever(weights=[0.4, 0.6])` with plain loops |
| `src/knowledgehub/api/main.py` | Updated | Exposed `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, and `GET /cases/{case_id}/audit` |
| `notebooks/d37_01_specialist_workers_supervisor.ipynb` | Created | Assignment 37.1 reference notebook on specialist workers and supervisor routing |
| `notebooks/d37_02_human_approval_interrupt.ipynb` | Created | Assignment 37.2 reference notebook on LangGraph `interrupt()` and `Command(resume=...)` |
| `notebooks/d37_03_memory_boundaries.ipynb` | Created | Assignment 37.3 reference notebook on graph state, session memory, and long-term memory boundaries |
| `tests/unit/test_day37_review.py` | Created | Unit tests for `approve`, `override` (required reason), `request_more_information`, audit timeline, and FastAPI endpoints |

---

## 2. Basic Aims of Day 37

1. **Separate Specialist Roles:** Split policy interpretation (`policy_specialist`), SOP evidence checking (`evidence_specialist`), and coordination (`assessment_coordinator`) without altering authoritative tool facts.
2. **Human-in-the-Loop Pause & Resume:** Pause the LangGraph workflow at `interrupt()` before any consequential decision and resume from the saved checkpoint via `Command(resume=...)`.
3. **Audit & Memory Boundaries:** Keep `ai_recommendation` separate from `human_decision`, record full audit transitions (`reviewer_id`, `old_status`, `new_status`, `decision`, `reason`, `timestamp`), and keep graph state, session memory, and SQLite audit records isolated.

---

## 3. How It Was Implemented

### A. Specialists & Supervisor Graph (`agents/specialists.py` & `workflows/specialist_graph.py`)
- `specialists.py` uses `_ask_llm()` (`ChatPromptTemplate | ChatGoogleGenerativeAI | StrOutputParser()`) inside `policy_specialist` and `evidence_specialist`, with `assessment_coordinator` deriving `ai_recommendation` (`needs_review`, `needs_information`, or `ready_for_human_review`). All nodes take `state` and return `{**state, ...}`.
- `specialist_graph.py` defines `SpecialistState`, `supervisor_node`, and `build_specialist_graph()` using `StateGraph` + `add_conditional_edges`.

### B. Human Review Pause/Resume & SQLite Persistence (`workflows/review.py` & `services/reviews.py`)
- `submit_for_review()` runs tools + specialists, pauses at `interrupt(...)` with `InMemorySaver()`, and stores the review request in `storage/application.db`.
- `decide_review()` validates `approve`, `override` (requires non-empty `reason` → `REASON_REQUIRED` if missing), or `request_more_information`, resumes the paused thread via `Command(resume=...)`, and appends to `audit_events`.

### C. FastAPI Endpoints (`api/main.py`)
- `POST /claims/{claim_id}/submit-for-review`
- `POST /reviews/{review_id}/decision`
- `GET /cases/{case_id}/audit`

---

## 4. Feature Updates & Additions

- **No Comprehensions Across `src/`:** Replaced all list, dict, and generator comprehensions across `src/knowledgehub/` with plain `for` loops.
- **Simplified `search.py`:** Refactored `similarity_search`, `keyword_search`, and `hybrid_search` to use `as_retriever()`, `BM25Retriever.from_documents()`, and `EnsembleRetriever(retrievers=[bm25_retriever, vector_retriever], weights=[0.4, 0.6])`.
- **Verification:** `.venv\Scripts\python.exe -m pytest` passed (**24 passed, 1 warning in 19.28s**).
