# Day 36 — LangGraph Claim Assessment Workflow

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/workflows/assessment.py` | Created | `ClaimAssessmentState` (`TypedDict` + `operator.add` reducers), 6 testable nodes, `StateGraph` with conditional routing, `InMemorySaver` checkpointing, and `run_preliminary_assessment()` |
| `src/knowledgehub/workflows/__init__.py` | Created / Updated | Exported `ClaimAssessmentState`, all 6 nodes, `build_assessment_graph`, and `run_preliminary_assessment` |
| `src/knowledgehub/tools/claims.py` | Updated | Added `evidence_present` and `evidence_missing` fields to `get_claim_details()` |
| `src/knowledgehub/api/main.py` | Updated | Exposed `POST /claims/{claim_id}/preliminary-assessment` |
| `notebooks/d36_01_typed_state_and_reducers.ipynb` | Created | Assignment 36.1 reference notebook on typed state and list reducers |
| `notebooks/d36_02_agent_loop_routing.ipynb` | Created | Assignment 36.2 reference notebook on agent loop, `ToolNode`, and routing |
| `notebooks/d36_03_bounded_planning.ipynb` | Created | Assignment 36.3 reference notebook on bounded planning and execution |
| `tests/unit/test_day36_workflow.py` | Created | Unit tests for `CLM-1004`, `CLM-1005` (expired), `CLM-1003` (missing evidence), `CLM-9999` (early exit), and FastAPI endpoint |

---

## 2. Basic Aims of Day 36

1. **Controlled Assessment Workflow:** Convert separate Day 33–35 tools and RAG retrieval into a repeatable LangGraph `StateGraph` with typed state.
2. **Deterministic Routing:** Route claims strictly from structured state fields (`claim_not_found`, `needs_review`, `needs_information`, `ready_for_human_review`) rather than free-form LLM text.
3. **Bounded & Inspectable Execution:** Enforce a `recursion_limit`, persist state with a checkpointer (`InMemorySaver`), and record per-node execution `trace` entries (`node`, `duration_ms`, `status`, `summary`).
4. **API Exposure:** Expose `POST /claims/{claim_id}/preliminary-assessment`.

---

## 3. How It Was Implemented

### A. Typed State & Reducers (`src/knowledgehub/workflows/assessment.py`)
- `ClaimAssessmentState(TypedDict)` tracks `claim_id`, `role`, `claim`, `policy_result`, `retrieved_evidence`, `estimate`, `preliminary_report`, `missing_information`, `errors` (`operator.add`), `trace` (`operator.add`), and `status`.

### B. Six Testable Nodes
1. `load_claim`: Calls `get_claim_details(claim_id)`. If missing, records `CLAIM_NOT_FOUND` and exits early. Otherwise extracts mandatory missing evidence (ignoring `*_if_required` optional items).
2. `check_policy`: Calls `lookup_policy_coverage()`.
3. `retrieve_evidence`: Calls `hybrid_search()` with `role` filtering (default `"claims_officer"`).
4. `calculate_estimate`: Calls `calculate_repair_estimate()`.
5. `prepare_assessment`: Builds `preliminary_report` with summary, policy status, coverage result, citations, missing info, estimate, and uncertainty note.
6. `route_assessment`: Routes inactive/not-covered policies to `needs_review`, missing mandatory evidence to `needs_information`, and complete active claims to `ready_for_human_review`.

### C. Graph Compilation & Execution
- `build_assessment_graph()` wires `START -> load_claim`, conditional edge (`check_policy` or `END`), and linear progression through `route_assessment -> END` with `InMemorySaver()`.
- `run_preliminary_assessment()` invokes the graph with `thread_id` and `recursion_limit=12`.

---

## 4. Feature Updates & Additions

- **`get_claim_details()` Evidence Fields (`src/knowledgehub/tools/claims.py`):** Added `evidence_present` and `evidence_missing` to the returned dict so `load_claim` can route missing-evidence claims (`CLM-1003`) to `needs_information`.
- **FastAPI Route (`src/knowledgehub/api/main.py`):** Added `POST /claims/{claim_id}/preliminary-assessment`.
- **Verification:** `.venv\Scripts\python.exe -m pytest` passed (**20 passed, 1 warning in 12.53s**).
