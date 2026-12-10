# Day 35 — Gemini Function Calling and Three Claims Tools

## 1. Files Worked On

| File | Action | Purpose |
|---|---|---|
| `src/knowledgehub/tools/claims.py` | Created | Pydantic input schemas (`ClaimDetailsInput`, `PolicyCoverageInput`, `RepairEstimateInput`), 3 deterministic Python tools (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`), and `TOOLS` list |
| `src/knowledgehub/tools/__init__.py` | Created / Updated | Exported `TOOLS` and all three tool functions |
| `src/knowledgehub/agents/claim_assistant.py` | Created | Bounded Gemini tool-calling loop `run_claim_assistant()` with `max_steps=5`, structured logging, and execution trace |
| `src/knowledgehub/agents/__init__.py` | Created / Updated | Exported `run_claim_assistant` |
| `src/knowledgehub/api/main.py` | Updated | Added `POST /claims/assist` wrapping `run_claim_assistant()` |
| `notebooks/d35_01_chain_workflow_agent.ipynb` | Created | Assignment 35.1 notebook comparing fixed LCEL chain vs. bounded tool-calling agent |
| `notebooks/d35_02_typed_business_tools.ipynb` | Created | Assignment 35.2 notebook for Pydantic schemas, deterministic coverage rules, and Gemini tool binding |
| `notebooks/d35_03_langgraph_workflow.ipynb` | Created | Assignment 35.3 notebook modelling a 3-node `StateGraph` with a conditional edge |
| `tests/unit/test_day35_tools.py` | Created | Unit tests covering all 7 cases in `data/evaluation/tool_test_cases.json`, invalid dates, and bounded agent trace |

---

## 2. Basic Aims of Day 35

1. **Authoritative Claim Lookup:** Fetch claim records from `data/synthetic_db/claims.json` and return `CLAIM_NOT_FOUND` for unknown IDs instead of inventing details.
2. **Deterministic Coverage Rules:** Run policy period, cancellation, third-party-only, and wear-and-tear checks in Python over `data/synthetic_db/policies.json` (never via LLM guessing).
3. **Deterministic Repair Estimates:** Calculate parts, labour, tax, and total from `data/synthetic_db/rate_card.json` so identical inputs always yield identical totals.
4. **Bounded Gemini Tool Calling:** Let Gemini choose which tools to call while the application validates arguments, executes Python functions, logs each step, and caps loops with `max_steps`.

---

## 3. How It Was Implemented

### A. Three Deterministic Tools (`src/knowledgehub/tools/claims.py`)
- `get_claim_details(claim_id)`: Reads `claims.json`; returns claim facts or `{"ok": False, "error_code": "CLAIM_NOT_FOUND"}`.
- `lookup_policy_coverage(policy_number, incident_date, damage_type)`: Validates ISO dates (`INVALID_DATE`), checks `CANCEL-001`, `PERIOD-001`, `TP-OWN-001`, `WEAR-001`, `THEFT-001`, `FIRE-001`, and `OD-ACC-001` against `policies.json`, returning `coverage_result` (`not_covered` or `needs_review`).
- `calculate_repair_estimate(damage_type, vehicle_type, severity)`: Validates inputs against `rate_card.json` (`VALIDATION_ERROR` on invalid values) and computes `line_items`, `parts`, `labour`, `tax`, and `total` in `INR`.
- Wrapped all three functions with `StructuredTool.from_function(..., args_schema=...)` in `TOOLS`.

### B. Bounded Assistant (`src/knowledgehub/agents/claim_assistant.py`)
- `run_claim_assistant(question, max_steps=5)` binds `TOOLS` to Gemini via `llm.bind_tools(TOOLS)`.
- Loops up to `max_steps`, executes any requested tool in Python, logs `tool`, `args`, `status`, `duration_ms`, and `error_code` (without secrets), and appends `ToolMessage` results back to the model until Gemini produces a preliminary assessment.

### C. Notebooks (`d35_01`–`d35_03`)
- Built and executed three standalone notebooks (`d35_01_chain_workflow_agent.ipynb`, `d35_02_typed_business_tools.ipynb`, `d35_03_langgraph_workflow.ipynb`), including `sys.path.insert(0, "../src")` so `knowledgehub` imports cleanly in any Jupyter kernel.

---

## 4. Feature Updates & Additions

- **FastAPI Endpoint (`src/knowledgehub/api/main.py`):** Added `POST /claims/assist` (`ClaimAssistRequest` with `question` and `max_steps=5`) so the Day 35 assistant is callable from Swagger UI (`/docs`).
- **Simple, Readable Style:** Simplified `claims.py` and `claim_assistant.py` to use plain `with open(...)`, standard `for` loops, and straightforward `if/elif/else` checks.
- **Verification:**
  - `uv run pytest`: **16 passed, 1 warning in 8.76s** (including `test_day35_tools.py`).
  - Live demo prompts verified: `CLM-1004` invoked all 3 tools (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`); `CLM-9999` returned `CLAIM_NOT_FOUND`.
