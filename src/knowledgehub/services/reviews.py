from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from knowledgehub.services.db import AuditEvent, Review, get_engine


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _review_to_dict(row: Review) -> dict:
    return {
        "review_id": row.review_id,
        "claim_id": row.claim_id,
        "thread_id": row.thread_id,
        "status": row.status,
        "ai_recommendation": row.ai_recommendation,
        "human_decision": row.human_decision,
        "reviewer_id": row.reviewer_id,
        "reason": row.reason,
        "evidence_refs": json.loads(row.evidence_refs_json or "[]"),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def create_review_request(
    claim_id: str,
    thread_id: str,
    ai_recommendation: str,
    evidence_refs: list[dict],
    db_file: Path | None = None,
) -> dict:
    review_id = f"REV-{uuid.uuid4().hex[:8].upper()}"
    now = _now_iso()
    engine = get_engine(db_file)

    with Session(engine) as session:
        session.add(
            Review(
                review_id=review_id,
                claim_id=claim_id,
                thread_id=thread_id,
                status="awaiting_human_review",
                ai_recommendation=ai_recommendation,
                evidence_refs_json=json.dumps(evidence_refs),
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            AuditEvent(
                case_id=claim_id,
                review_id=review_id,
                actor_id="system",
                old_status=None,
                new_status="awaiting_human_review",
                decision="submitted",
                reason=ai_recommendation,
                timestamp=now,
            )
        )
        session.commit()

    return get_review(review_id, db_file=db_file)


def get_review(review_id: str, db_file: Path | None = None) -> dict | None:
    engine = get_engine(db_file)
    with Session(engine) as session:
        row = session.get(Review, review_id)
        if not row:
            return None
        return _review_to_dict(row)


def list_pending_reviews(db_file: Path | None = None) -> list[dict]:
    engine = get_engine(db_file)
    with Session(engine) as session:
        rows = session.scalars(
            select(Review)
            .where(Review.status == "awaiting_human_review")
            .order_by(Review.created_at.desc())
        ).all()
        return [_review_to_dict(row) for row in rows]


def record_review_decision(
    review_id: str,
    decision: str,
    reviewer_id: str,
    reason: str = "",
    db_file: Path | None = None,
) -> dict:
    engine = get_engine(db_file)
    status_map = {
        "approve": "approved_for_next_step",
        "decline": "declined_by_reviewer",
        "override": "overridden_by_reviewer",
        "request_more_information": "more_information_requested",
    }
    new_status = status_map[decision]
    now = _now_iso()

    with Session(engine) as session:
        row = session.get(Review, review_id)
        if not row:
            return {"ok": False, "error_code": "REVIEW_NOT_FOUND"}
        old_status = row.status
        if old_status == new_status:
            return {"ok": False, "error_code": "ALREADY_DECIDED", "review": _review_to_dict(row)}

        row.human_decision = decision
        row.reviewer_id = reviewer_id
        row.reason = reason
        row.status = new_status
        row.updated_at = now

        session.add(
            AuditEvent(
                case_id=row.claim_id,
                review_id=review_id,
                actor_id=reviewer_id,
                old_status=old_status,
                new_status=new_status,
                decision=decision,
                reason=reason,
                timestamp=now,
            )
        )
        session.commit()

    return {"ok": True, "review": get_review(review_id, db_file=db_file)}


def get_case_audit(case_id: str, db_file: Path | None = None) -> list[dict]:
    engine = get_engine(db_file)
    with Session(engine) as session:
        rows = session.scalars(
            select(AuditEvent).where(AuditEvent.case_id == case_id).order_by(AuditEvent.id.asc())
        ).all()
        return [
            {
                "id": r.id,
                "case_id": r.case_id,
                "review_id": r.review_id,
                "actor_id": r.actor_id,
                "old_status": r.old_status,
                "new_status": r.new_status,
                "decision": r.decision,
                "reason": r.reason,
                "timestamp": r.timestamp,
            }
            for r in rows
        ]
