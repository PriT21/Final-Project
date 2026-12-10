import inspect
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from knowledgehub.agents import run_claim_assistant
from knowledgehub.ingestion import index_documents
from knowledgehub.memory import clear_session, get_recent_messages
from knowledgehub.rag import answer_question
from knowledgehub.retrieval import hybrid_search, keyword_search, rerank_search, similarity_search
from knowledgehub.services import get_case_audit
from knowledgehub.workflows import decide_review, run_preliminary_assessment, submit_for_review

app = FastAPI(title="KnowledgeHub API")

RetrievalMethod = Literal["dense", "bm25", "hybrid", "rerank"]

SEARCH_FNS = {
    "dense": similarity_search,
    "bm25": keyword_search,
    "hybrid": hybrid_search,
    "rerank": rerank_search,
}


class KnowledgeQueryRequest(BaseModel):
    question: str
    source_types: list[str] | None = None
    top_k: int = 5
    session_id: str | None = None
    method: RetrievalMethod = "hybrid"
    role: str | None = None
    department: str | None = None


class SearchRequest(BaseModel):
    question: str
    source_types: list[str] | None = None
    top_k: int = 5
    method: RetrievalMethod = "hybrid"
    role: str | None = None
    department: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ingestion/run")
def run_ingestion():
    return index_documents()


def _run_search(req: SearchRequest, method: RetrievalMethod):
    filters = {}
    if req.role is not None:
        filters["role"] = req.role
    if req.department:
        filters["department"] = req.department
    docs = SEARCH_FNS[method](req.question, source_types=req.source_types, k=req.top_k, **filters)
    results = []
    for d in docs:
        results.append({
            "chunk_id": d.metadata["chunk_id"],
            "document_id": d.metadata["document_id"],
            "source_type": d.metadata["source_type"],
            "page": d.metadata.get("page", 1),
            "text": d.page_content,
        })
    return {"method": method, "results": results}


def _run_query(req: KnowledgeQueryRequest, method: RetrievalMethod):
    params = inspect.signature(answer_question).parameters
    kwargs = {"question": req.question, "source_types": req.source_types, "top_k": req.top_k}
    if "method" in params and method != "hybrid":
        kwargs["method"] = method
    if "session_id" in params and req.session_id:
        kwargs["session_id"] = req.session_id
    if "role" in params and req.role is not None:
        kwargs["role"] = req.role
    if "department" in params and req.department:
        kwargs["department"] = req.department
    return answer_question(**kwargs)


@app.post("/knowledge/search")
def search_knowledge(req: SearchRequest):
    return _run_search(req, req.method)


@app.post("/knowledge/search/{method}")
def search_knowledge_by_method(method: RetrievalMethod, req: SearchRequest):
    return _run_search(req, method)


@app.post("/knowledge/query")
def query_knowledge(req: KnowledgeQueryRequest):
    return _run_query(req, req.method)


@app.post("/knowledge/query/{method}")
def query_knowledge_by_method(method: RetrievalMethod, req: KnowledgeQueryRequest):
    return _run_query(req, method)


@app.get("/sessions/{session_id}")
def get_session(session_id: str):
    return {"session_id": session_id, "messages": get_recent_messages(session_id, max_turns=3)}


@app.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    clear_session(session_id)
    return {"session_id": session_id, "cleared": True}


class ClaimAssistRequest(BaseModel):
    question: str
    max_steps: int = 5


@app.post("/claims/assist")
def assist_claim(req: ClaimAssistRequest):
    return run_claim_assistant(req.question, max_steps=req.max_steps)


@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, role: str = "claims_officer"):
    return run_preliminary_assessment(claim_id=claim_id, role=role)


class ReviewDecisionRequest(BaseModel):
    decision: Literal["approve", "override", "request_more_information"]
    reviewer_id: str
    reason: str = ""


@app.post("/claims/{claim_id}/submit-for-review")
def submit_claim_for_review(claim_id: str, role: str = "claims_officer"):
    return submit_for_review(claim_id=claim_id, role=role)


@app.post("/reviews/{review_id}/decision")
def submit_review_decision(review_id: str, req: ReviewDecisionRequest):
    return decide_review(
        review_id=review_id,
        decision=req.decision,
        reviewer_id=req.reviewer_id,
        reason=req.reason,
    )


@app.get("/cases/{case_id}/audit")
def case_audit_timeline(case_id: str):
    return {"case_id": case_id, "events": get_case_audit(case_id)}
