from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

from knowledgehub.config.settings import get_settings


def _db_path(db_file: Path | None = None) -> Path:
    path = db_file or (get_settings().project_root / "storage" / "application.db")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect(db_file: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS reviews (
            review_id TEXT PRIMARY KEY,
            claim_id TEXT NOT NULL,
            thread_id TEXT NOT NULL,
            ai_recommendation TEXT NOT NULL,
            human_decision TEXT,
            reviewer_id TEXT,
            reason TEXT,
            status TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            review_id TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            old_status TEXT,
            new_status TEXT NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT,
            timestamp TEXT NOT NULL
        )"""
    )
    conn.commit()
    return conn


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_review_request(
    claim_id: str,
    thread_id: str,
    ai_recommendation: str,
    evidence_refs: list[dict],
    db_file: Path | None = None,
) -> dict:
    review_id = f"REV-{uuid.uuid4().hex[:8].upper()}"
    now = _now_iso()
    with _connect(db_file) as conn:
        conn.execute(
            """INSERT INTO reviews
               (review_id, claim_id, thread_id, ai_recommendation, status, evidence_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (review_id, claim_id, thread_id, ai_recommendation, "awaiting_human_review", json.dumps(evidence_refs), now, now),
        )
        conn.execute(
            """INSERT INTO audit_events
               (case_id, review_id, actor_id, old_status, new_status, decision, reason, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (claim_id, review_id, "system", None, "awaiting_human_review", "submitted", ai_recommendation, now),
        )
    return get_review(review_id, db_file=db_file)


def get_review(review_id: str, db_file: Path | None = None) -> dict | None:
    with _connect(db_file) as conn:
        row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (review_id,)).fetchone()
    if not row:
        return None
    data = dict(row)
    data["evidence_refs"] = json.loads(data.pop("evidence_json"))
    return data


def record_review_decision(
    review_id: str,
    decision: str,
    reviewer_id: str,
    reason: str = "",
    db_file: Path | None = None,
) -> dict:
    review = get_review(review_id, db_file=db_file)
    if not review:
        return {"ok": False, "error_code": "REVIEW_NOT_FOUND"}

    status_map = {
        "approve": "approved_for_next_step",
        "override": "overridden_by_reviewer",
        "request_more_information": "more_information_requested",
    }
    new_status = status_map[decision]
    old_status = review["status"]
    if old_status == new_status:
        return {"ok": False, "error_code": "ALREADY_DECIDED", "review": review}
    now = _now_iso()

    with _connect(db_file) as conn:
        conn.execute(
            """UPDATE reviews
               SET human_decision = ?, reviewer_id = ?, reason = ?, status = ?, updated_at = ?
               WHERE review_id = ?""",
            (decision, reviewer_id, reason, new_status, now, review_id),
        )
        conn.execute(
            """INSERT INTO audit_events
               (case_id, review_id, actor_id, old_status, new_status, decision, reason, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (review["claim_id"], review_id, reviewer_id, old_status, new_status, decision, reason, now),
        )
    return {"ok": True, "review": get_review(review_id, db_file=db_file)}


def get_case_audit(case_id: str, db_file: Path | None = None) -> list[dict]:
    with _connect(db_file) as conn:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE case_id = ? ORDER BY id ASC",
            (case_id,),
        ).fetchall()
    events = []
    for r in rows:
        events.append(dict(r))
    return events
