# KnowledgeHub — Motor Claims Resolution Assistant

An incremental 9-day RAG and LangGraph agentic AI application for **Northstar Assurance** (decision support only, synthetic data only).

## Project Structure

- `data/`: Synthetic documents (`raw/`), structured JSON data (`synthetic_db/`), evaluation questions (`evaluation/`), and workflow scenarios (`agent_scenarios/`).
- `notebooks/`: Separate workspace for class experiments and comparisons. Only the cleanest, best approach is promoted to `src/knowledgehub/`.
- `src/knowledgehub/`: Main application code, kept simple and modular:
  - `config/`: Settings loaded from `.env`
  - `ingestion/`: Document loading, metadata checks, chunking, ChromaDB indexing
  - `retrieval/`: Dense search, BM25, RRF, cross-encoder reranking, role filters, knowledge graph
  - `rag/`: Prompts, query contextualisation, citation-grounded answers
  - `tools/`: Deterministic claim lookup, policy rules, repair estimate calculator
  - `agents/`: Gemini tool-calling, specialists, and Day 39 ADK comparison POC
  - `workflows/`: LangGraph state, nodes, routing, and human-review pause/resume
  - `memory/`: Session-isolated history, summaries, and simple TTL cache
  - `mcp/`: FastMCP server and client
  - `services/`: Shared business services, persistence, and audit helpers
  - `api/`: FastAPI entry point and endpoints
- `storage/`: Gitignored runtime data (`chroma_db/`, `checkpoints/`).
- `tests/`: `unit/`, `integration/`, and `evaluation/` tests.
- `scripts/`: Helper CLI scripts (e.g., ingestion / Chroma rebuild).

## Day 32–40 Progress

- [x] **Day 32** — Document ingestion, metadata validation, chunking comparison, and persistent ChromaDB (`notebooks/d32_*.ipynb`, `src/knowledgehub/ingestion/`)
- [ ] **Day 33** — Grounded RAG, hybrid search (dense + BM25 + RRF), cross-encoder reranking & evaluation
- [ ] **Day 34** — Role/metadata access filters, isolated session memory & knowledge graph
- [ ] **Day 35** — Gemini function calling & deterministic business tools
- [ ] **Day 36** — LangGraph preliminary claim assessment workflow
- [ ] **Day 37** — Specialist agents, human review pause/resume & memory boundaries
- [ ] **Day 38** — FastMCP server/client & bounded evidence research
- [ ] **Day 39** — Reliability, progress streaming & Google ADK comparison POC
- [ ] **Day 40** — Full evaluation suite, regression checks & release readiness

## Quick Commands (Day 32)

```powershell
.venv\Scripts\python.exe scripts\ingest_all.py
.venv\Scripts\pytest.exe -v
```
