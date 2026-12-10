# KnowledgeHub API — Sample Case Studies & Endpoint Guide

Start the FastAPI server:

```powershell
uv run uvicorn knowledgehub.api.main:app --reload
```

Open Swagger UI at `http://127.0.0.1:8000/docs` and use the **2 sample inputs** below for each endpoint.

---

## 1. `GET /health`
**Explanation:** Quick liveness check to verify the FastAPI server is running. No request body is needed.

- **Test Input 1 (Normal):** Click **Try it out** → **Execute** → returns `{"status": "ok"}`.
- **Test Input 2 (PowerShell):**
  ```powershell
  Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/health"
  ```

---

## 2. `POST /ingestion/run`
**Explanation:** Runs the Day 32 ingestion pipeline (`index_documents()`). Loads the 19 PDFs, chunks them with deterministic IDs, embeds them with Gemini, and upserts them into ChromaDB without creating duplicates. No request body is needed.

- **Test Input 1 (Initial / Normal Run):** Click **Try it out** → **Execute** → returns `documents: 19`, `chunks_stored: 40`, `total_chunks: 40`.
- **Test Input 2 (Re-ingestion / No-Duplicate Check):** Click **Execute** a second time → `total_chunks` stays `40` (no duplicates).

---

## 3. `POST /knowledge/search`
**Explanation:** Retrieval-only search (does **not** call Gemini to generate an answer). Useful for checking which chunks `dense`, `bm25`, `hybrid`, or `rerank` retrieve and verifying role/department filters.

- **Test Input 1 (Exact ID + Hybrid Search):**
  ```json
  {
    "question": "HIST-006",
    "source_types": null,
    "top_k": 5,
    "method": "hybrid",
    "role": "claims_reviewer",
    "department": null
  }
  ```
- **Test Input 2 (Role-Filtered Policy Search — `claims_officer` cannot see `HIST-*`):**
  ```json
  {
    "question": "HIST-006",
    "source_types": null,
    "top_k": 5,
    "method": "bm25",
    "role": "claims_officer",
    "department": null
  }
  ```

---

## 4. `POST /knowledge/search/{method}`
**Explanation:** Same retrieval-only search as `/knowledge/search`, but selects the retriever (`dense`, `bm25`, `hybrid`, or `rerank`) directly in the URL path instead of the JSON body.

- **Test Input 1 (`method = dense`, Paraphrased SOP Question):**
  ```json
  {
    "question": "What documents must be collected before a surveyor is assigned?",
    "source_types": ["sop"],
    "top_k": 5,
    "role": "claims_officer",
    "department": null
  }
  ```
- **Test Input 2 (`method = rerank`, Estimate Validation):**
  ```json
  {
    "question": "What is the process for validating a repair estimate?",
    "source_types": null,
    "top_k": 5,
    "role": "claims_officer",
    "department": null
  }
  ```

---

## 5. `POST /knowledge/query`
**Explanation:** Full grounded RAG endpoint. Retrieves top-`k` chunks, includes recent `session_id` memory in context, and returns a cited answer (`[doc_id, p.X]`) or `INSUFFICIENT_CONTEXT:` when evidence is missing.

- **Test Input 1 (Turn 1 of a Session):**
  ```json
  {
    "question": "What is covered under POL-001 comprehensive motor policy?",
    "source_types": null,
    "top_k": 5,
    "session_id": "case-1",
    "method": "hybrid",
    "role": "claims_officer",
    "department": null
  }
  ```
- **Test Input 2 (Turn 2 Follow-up in Same Session — Uses Session Memory):**
  ```json
  {
    "question": "What about theft?",
    "source_types": null,
    "top_k": 5,
    "session_id": "case-1",
    "method": "rerank",
    "role": "claims_officer",
    "department": null
  }
  ```

---

## 6. `POST /knowledge/query/{method}`
**Explanation:** Same grounded RAG endpoint as `/knowledge/query`, selecting `dense`, `bm25`, `hybrid`, or `rerank` via the URL path.

- **Test Input 1 (`method = hybrid`, Answerable Policy Question):**
  ```json
  {
    "question": "Does third-party-only cover damage to the policyholder's own vehicle?",
    "source_types": ["policy"],
    "top_k": 5,
    "session_id": null,
    "role": "claims_officer",
    "department": null
  }
  ```
- **Test Input 2 (`method = rerank`, Unanswerable Abstention Check):**
  ```json
  {
    "question": "What is Northstar's official towing reimbursement limit for electric vehicles?",
    "source_types": null,
    "top_k": 5,
    "session_id": null,
    "role": "claims_officer",
    "department": null
  }
  ```

---

## 7. `GET /sessions/{session_id}`
**Explanation:** Inspects the last 3 conversation turns stored for a given `session_id`, proving session isolation (Session B cannot see Session A's messages).

- **Test Input 1 (Active Session):** `session_id = "case-1"` → returns the `human` and `ai` messages saved from `/knowledge/query`.
- **Test Input 2 (Isolated / Empty Session):** `session_id = "case-2"` → returns `{"session_id": "case-2", "messages": []}` (zero leakage from `case-1`).

---

## 8. `DELETE /sessions/{session_id}`
**Explanation:** Clears the stored conversation history for one `session_id` without affecting other sessions.

- **Test Input 1 (Clear Active Session):** `session_id = "case-1"` → returns `{"session_id": "case-1", "cleared": true}`.
- **Test Input 2 (Clear Non-Existent Session):** `session_id = "unknown-session"` → safely returns `{"session_id": "unknown-session", "cleared": true}`.

---

## 9. `POST /claims/assist`
**Explanation:** Day 35 tool-calling assistant (`run_claim_assistant()`). Gemini selects from three deterministic Python tools (`get_claim_details`, `lookup_policy_coverage`, `calculate_repair_estimate`), executes them safely, and returns a preliminary assessment with a full tool `trace`.

- **Test Input 1 (Valid Claim Requiring All 3 Tools):**
  ```json
  {
    "question": "Review claim CLM-1004. Check its status, policy coverage on the incident date, and provide an indicative repair estimate.",
    "max_steps": 5
  }
  ```
- **Test Input 2 (Unknown Claim — Must Return `CLAIM_NOT_FOUND` Without Inventing Details):**
  ```json
  {
    "question": "Review claim CLM-9999.",
    "max_steps": 5
  }
  ```
