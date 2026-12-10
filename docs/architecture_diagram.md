# KnowledgeHub — Architecture & Orchestration Diagrams (Days 32–37)

## 1. Full System Architecture (All `.py` Modules)

```mermaid
flowchart TD
    UI["app.py (Streamlit Frontend)"] -->|HTTP JSON| API["api/main.py (FastAPI Routes)"]
    CFG["config/settings.py (Env & Paths)"] -.-> API
    CFG -.-> ING_EMB["ingestion/embeddings.py"]
    CFG -.-> ING_IDX["ingestion/indexer.py"]
    CFG -.-> RAG["rag/chain.py"]
    CFG -.-> TOOLS["tools/claims.py"]

    subgraph Ingestion["Day 32: Ingestion Pipeline"]
        ING_LOAD["ingestion/loaders.py (load_documents)"]
        ING_META["ingestion/metadata.py (load_metadata_map, validate_metadata)"]
        ING_CHUNK["ingestion/chunking.py (chunk_documents)"]
        ING_EMB --> ING_IDX
        ING_LOAD --> ING_META --> ING_CHUNK --> ING_IDX["ingestion/indexer.py (index_documents, get_vector_store)"]
    end

    subgraph Retrieval_RAG["Days 33–34: Retrieval, Memory & Grounded RAG"]
        FILT["retrieval/filters.py (build_chroma_filter, ROLE_ACCESS)"]
        SEARCH["retrieval/search.py (similarity, keyword, hybrid, rerank)"]
        MEM["memory/session.py (get_recent_messages, add_turn, clear_session)"]
        RAG["rag/chain.py (answer_question, build_rag_chain)"]
        FILT --> SEARCH
        SEARCH --> RAG
        MEM --> RAG
    end

    subgraph Tools_Agents["Days 35 & 37: Deterministic Tools & Agents"]
        TOOLS["tools/claims.py (get_claim_details, lookup_policy_coverage, calculate_repair_estimate)"]
        ASSIST["agents/claim_assistant.py (run_claim_assistant)"]
        SPEC["agents/specialists.py (policy_specialist, evidence_specialist, assessment_coordinator)"]
        TOOLS --> ASSIST
        TOOLS --> SPEC
        SEARCH --> SPEC
    end

    subgraph Workflows_Services["Days 36–37: LangGraph Orchestration & Persistence"]
        ASSESS["workflows/assessment.py (build_assessment_graph, run_preliminary_assessment)"]
        SPEC_GRAPH["workflows/specialist_graph.py (supervisor_node, build_specialist_graph)"]
        REVIEW["workflows/review.py (build_review_graph, submit_for_review, decide_review)"]
        REV_SVC["services/reviews.py (create_review_request, record_review_decision, get_case_audit)"]
        TOOLS --> ASSESS
        SEARCH --> ASSESS
        SPEC --> SPEC_GRAPH
        ASSESS --> REVIEW
        SPEC --> REVIEW
        REVIEW --> REV_SVC
    end

    subgraph Storage["Storage & Data"]
        CHROMA[("storage/chroma_db (ChromaDB)")]
        SQLITE[("storage/application.db (SQLite Reviews & Audit)")]
        DATA[("data/ (PDFs & synthetic_db JSON)")]
    end

    API -->|"POST /ingestion/run"| ING_IDX
    API -->|"POST /knowledge/search"| SEARCH
    API -->|"POST /knowledge/query"| RAG
    API -->|"GET/DELETE /sessions/{id}"| MEM
    API -->|"POST /claims/assist"| ASSIST
    API -->|"POST /claims/{id}/preliminary-assessment"| ASSESS
    API -->|"POST /claims/{id}/submit-for-review & /reviews/{id}/decision"| REVIEW
    API -->|"GET /cases/{id}/audit"| REV_SVC

    DATA --> ING_LOAD
    DATA --> TOOLS
    ING_IDX --> CHROMA
    CHROMA --> SEARCH
    REV_SVC --> SQLITE
```

---

## 2. LangGraph & Human-in-the-Loop Orchestration (Days 36–37)

```mermaid
flowchart LR
    START(["POST /claims/{claim_id}/preliminary-assessment"]) --> LC["load_claim (tools/claims.py)"]
    LC --> CP["check_policy (lookup_policy_coverage)"]
    CP --> RE["retrieve_evidence (retrieval/search.py)"]
    RE --> CE["calculate_estimate (calculate_repair_estimate)"]
    CE --> PA["prepare_assessment"]
    PA --> RA["route_assessment"]
    RA --> END_A(["Preliminary Assessment + Trace"])

    SUBMIT(["POST /claims/{claim_id}/submit-for-review"]) --> PREP["workflows/review.py (_prepare_nodes)"]
    PREP --> SP["agents/specialists.py (policy_specialist & evidence_specialist)"]
    SP --> COORD["assessment_coordinator"]
    COORD --> CREATE_REV["services/reviews.py (create_review_request -> SQLite)"]
    CREATE_REV --> PAUSE{{"Human Review Interrupt (Pending Decision)"}}

    DECIDE(["POST /reviews/{review_id}/decision"]) --> REC["services/reviews.py (record_review_decision)"]
    REC --> D_TYPE{"Decision Type"}
    D_TYPE -->|"approve"| DONE["Approved & Logged"]
    D_TYPE -->|"override"| DONE2["Overridden & Logged"]
    D_TYPE -->|"request_more_information"| DONE3["More Info Requested & Logged"]
    DONE & DONE2 & DONE3 --> AUDIT(["GET /cases/{case_id}/audit"])
```
