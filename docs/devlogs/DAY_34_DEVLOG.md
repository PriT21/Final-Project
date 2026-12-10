# Day 34 — Enterprise Filters & Session Memory

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/memory/session.py` | Created | Session-isolated conversation memory (`_SESSIONS` dict) with 3-turn sliding window |
| `src/knowledgehub/memory/__init__.py` | Updated | Exported `get_session_history`, `add_turn`, `get_recent_messages`, `format_history`, `clear_session` |
| `src/knowledgehub/retrieval/filters.py` | Created | Role-based access control (`claims_officer`, `claims_reviewer`, fail-closed) and Chroma metadata filter builder |
| `src/knowledgehub/retrieval/search.py` | Updated | Added `**filters` support (`role`, `department`, `version`, `effective_date`) to `similarity_search`, `keyword_search`, `hybrid_search`, and `rerank_search` |
| `src/knowledgehub/retrieval/__init__.py` | Updated | Exported filter helpers alongside search functions |
| `src/knowledgehub/rag/chain.py` | Updated | Wired session memory (`history_text` in context), role/metadata filters, and `applied_filters` debug field |
| `src/knowledgehub/api/main.py` | Updated | Added `role` and `department` options to `/knowledge/query` & `/knowledge/search`, plus `GET /sessions/{session_id}` and `DELETE /sessions/{session_id}` |
| `tests/unit/test_day34_memory_filters_graph.py` | Created | Unit tests for session isolation, 3-turn window, and fail-closed role filters |

---

## 2. Basic Aims of Day 34

1. **Session-Isolated Conversation Memory (Main Focus):** Allow multi-turn follow-up questions using `session_id` without ever leaking history between Session A and Session B.
2. **Role & Metadata Filtering (Fail Closed):** Ensure `claims_officer` only sees `shared` and `claims_officer` documents, `claims_reviewer` also sees `claims_reviewer` (`HIST-*`), and missing/unknown roles return no documents.
3. **Light Query Rewriting:** Rewrite follow-up questions into standalone search queries using recent session history while still passing the original question to Gemini.
4. **Light Knowledge Graph Expansion:** Expand queries with 1-hop related domain terms (policies, SOPs, coverages, exclusions, evidence) while preserving all role/access filters.
5. **Debug Visibility:** Return `rewritten_query`, `applied_filters`, and `graph_terms` in the RAG response.

---

## 3. How It Was Implemented

### A. Session Memory (`src/knowledgehub/memory/session.py`)
- Uses a simple Python dictionary `_SESSIONS: dict[str, list[dict[str, str]]]` keyed by `session_id` so each session is completely isolated.
- `add_turn(session_id, question, answer)` appends `"human"` and `"ai"` entries.
- `get_recent_messages(session_id, max_turns=3)` and `format_history(session_id, max_turns=3)` keep only the last 3 turns (`6` messages) and format them as `"User: ...\nAssistant: ..."`.
- `clear_session(session_id)` removes only that session's history.

### B. Role & Metadata Filters (`src/knowledgehub/retrieval/filters.py` & `search.py`)
- `ROLE_ACCESS` maps `"claims_officer"` → `["shared", "claims_officer"]` and `"claims_reviewer"` → `["shared", "claims_officer", "claims_reviewer"]`.
- `allowed_access_levels(role)` returns `[]` for `None` or any unknown role (fail closed).
- `build_chroma_filter(...)` returns `(where_dict, allowed)`. When `allowed` is `False`, `similarity_search` and `keyword_search` immediately return `[]` before anything reaches Gemini.
- Both dense (`Chroma`) and sparse (`BM25`) search apply the same metadata `where` filter.

### C. Light Query Rewriting (`src/knowledgehub/rag/chain.py`)
- `rewrite_query(question, history_text)` checks if `history_text` is empty:
  - **Single-turn (no history):** returns `question` unchanged with zero extra LLM calls.
  - **Follow-up (with history):** asks Gemini to rewrite the follow-up into a standalone retrieval query, while `rag_chain.invoke(...)` still receives the original `question`.

### D. Light Knowledge Graph (`src/knowledgehub/retrieval/graph.py`)
- `GRAPH` is a flat dictionary mapping entities (`POL-001`, `POL-002`, `POL-004`, `POL-005`, `OwnDamageCoverage`, `MotorClaim`, `BumperCollision`, `SOP-001`–`SOP-004`) to their 1-hop neighbours.
- `find_related_entities(entity_name)` returns `GRAPH.get(entity_name.strip(), [])`.
- `expand_query_with_graph(query)` appends matching 1-hop terms when `use_graph=True`, helping retrieval match related clauses without bypassing role filters.

---

## 4. Feature Updates & Additions

- **Method-Specific FastAPI URLs (`src/knowledgehub/api/main.py`):** Added `POST /knowledge/query/{method}` and `POST /knowledge/search/{method}` (`dense`, `bm25`, `hybrid`, `rerank`) so any retrieval mode can be selected directly from the URL or Swagger UI dropdown.
- **Session Inspection & Reset Endpoints:** Added `GET /sessions/{session_id}` (view last 3 turns) and `DELETE /sessions/{session_id}` (clear session memory).
- **Backward-Compatible Signature Handling:** `_run_query` in `api/main.py` inspects `answer_question` parameters via `inspect.signature` so existing Day 33 unit test doubles continue to pass without modification.
- **Verification (`uv run pytest`):** All **13 tests pass** (10 existing Day 32–33 tests + 3 new Day 34 tests in `tests/unit/test_day34_memory_filters_graph.py`).
