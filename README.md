# KnowledgeHub — Motor Claims Resolution Assistant

An incremental RAG and LangGraph agentic AI application for **Northstar Assurance** (decision support only, synthetic data only).

---

## Architecture & Diagrams

See [docs/architecture_diagram.md](docs/architecture_diagram.md) for the full Mermaid system architecture (all `.py` modules) and LangGraph Human-in-the-Loop orchestration flow.

---

## Project Structure

- `app.py`: Streamlit frontend (`http://localhost:8501`) with 3 tabs: **Knowledge Q&A**, **Assessment & Review**, and **Case Audit**.
- `.streamlit/config.toml`: Warm cream & deep forest green light theme.
- `data/`: Synthetic PDFs (`raw/`), structured JSON data (`synthetic_db/`), evaluation questions (`evaluation/`), and workflow scenarios (`agent_scenarios/`).
- `src/knowledgehub/`:
  - `config/settings.py`: Environment settings & paths loaded from `.env`.
  - `ingestion/`: PDF loading (`loaders.py`), metadata validation (`metadata.py`), chunking (`chunking.py`), Gemini embeddings (`embeddings.py`), ChromaDB indexing (`indexer.py`).
  - `retrieval/`: Role/metadata filters (`filters.py`), dense + BM25 + hybrid search (`search.py`).
  - `rag/chain.py`: Grounded RAG prompt, citation extraction, and abstention (`INSUFFICIENT_CONTEXT:`).
  - `memory/session.py`: Session-isolated 3-turn conversation history.
  - `tools/claims.py`: Deterministic `@tool` functions (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`).
  - `agents/`: Gemini tool-calling assistant (`claim_assistant.py`) and multi-agent specialists (`specialists.py`).
  - `workflows/`: LangGraph preliminary assessment (`assessment.py`), specialist supervisor graph (`specialist_graph.py`), and human-in-the-loop review (`review.py`).
  - `services/reviews.py`: SQLite persistence (`storage/application.db`) for review requests, decisions, and audit events.
  - `api/main.py`: FastAPI application and REST endpoints.
- `storage/`: Gitignored runtime data (`chroma_db/`, `application.db`, `checkpoints/`).
- `tests/`: Automated unit & integration tests (`python -m pytest -q`).

---

## How to Run

1. **Start the FastAPI backend:**
   ```powershell
   python -m uvicorn knowledgehub.api.main:app --reload
   ```
2. **Start the Streamlit frontend:**
   ```powershell
   python -m streamlit run app.py
   ```
3. **Run tests:**
   ```powershell
   python -m pytest -q
   ```

---

## Key Features Implemented (Days 32–37)

- **Role-Based Access Control (RBAC):**
  - **User (`claims_officer`):** Accesses `policy` and `sop` documents; runs preliminary assessments and submits claims for review.
  - **Admin (`claims_reviewer`):** Also accesses `historical_claim` (`HIST-*`) documents, runs PDF ingestion, and records final review decisions (`approve`, `override`, `request_more_information`).
- **All-in-One Knowledge Q&A:** Automatically routes general policy/SOP questions to grounded RAG (`/knowledge/query`) and claim-ID / repair-cost questions to the `@tool`-calling assistant (`/claims/assist`).
- **Human-in-the-Loop (HITL) Review & Audit:** Preliminary assessments pause at `awaiting_human_review` until an Admin records a decision; all transitions are logged in SQLite and visualized in **Case Audit**.

---

## Day 32–40 Progress

- [x] **Day 32** — Document ingestion, metadata validation, chunking, and persistent ChromaDB
- [x] **Day 33** — Grounded RAG, hybrid search (dense + BM25 + RRF), citations & abstention
- [x] **Day 34** — Role/metadata access filters & isolated session memory
- [x] **Day 35** — Gemini `@tool` function calling & deterministic business tools
- [x] **Day 36** — LangGraph preliminary claim assessment workflow
- [x] **Day 37** — Multi-agent specialists, human-in-the-loop review & SQLite audit trail
- [ ] **Day 38** — FastMCP server/client & bounded evidence research
- [ ] **Day 39** — Reliability, progress streaming & Google ADK comparison POC
- [ ] **Day 40** — Full evaluation suite, regression checks & release readiness
