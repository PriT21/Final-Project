from datetime import date
import json

from langchain_core.tools import tool

from knowledgehub.config.settings import get_settings


def read_db_file(name):
    path = get_settings().data_synthetic_db_dir / name
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@tool
def get_claim_details(claim_id: str) -> dict:
    """Fetch claim details by claim ID."""
    for item in read_db_file("claims.json"):
        if item["claim_id"].upper() == claim_id.strip().upper():
            return {
                "ok": True,
                "claim_id": item["claim_id"],
                "policy_number": item["policy_number"],
                "incident_date": item["incident_date"],
                "status": item["claim_status"],
                "vehicle_type": item["vehicle_type"],
                "damage_type": item["damage_type"],
                "severity": item["severity"],
                "reported_description": item["reported_description"],
                "stored_estimate": item["estimated_damage_amount"],
                "evidence_present": item.get("evidence_present", []),
                "evidence_missing": item.get("evidence_missing", []),
            }
    return {
        "ok": False,
        "error_code": "CLAIM_NOT_FOUND",
        "claim_id": claim_id,
        "available_claim_ids": [c["claim_id"] for c in read_db_file("claims.json")],
    }


def _coverage_output(policy_number, active, result, doc_id, rule_id, explanation):
    return {
        "ok": True,
        "policy_number": policy_number,
        "policy_active_on_date": active,
        "coverage_result": result,
        "applicable_clause_ids": [doc_id],
        "exclusions_checked": ["PERIOD-001", "CANCEL-001", "TP-OWN-001", "WEAR-001"],
        "rule_ids": [rule_id],
        "explanation": explanation,
    }


@tool
def get_policy_details(policy_number: str) -> dict:
    """Fetch policy details by policy number (e.g. POLICY-5002)."""
    for row in read_db_file("policies.json"):
        if row["policy_number"].upper() == policy_number.strip().upper():
            return {"ok": True, **row}
    return {
        "ok": False,
        "error_code": "POLICY_NOT_FOUND",
        "policy_number": policy_number,
        "available_policy_numbers": [p["policy_number"] for p in read_db_file("policies.json")],
    }


@tool
def lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str) -> dict:
    """Check policy period and coverage rules for an incident."""
    policy = None
    for row in read_db_file("policies.json"):
        if row["policy_number"].upper() == policy_number.strip().upper():
            policy = row
            break

    if policy is None:
        return {
        "ok": False,
        "error_code": "POLICY_NOT_FOUND",
        "policy_number": policy_number,
        "available_policy_numbers": [p["policy_number"] for p in read_db_file("policies.json")],
    }

    try:
        inc_date = date.fromisoformat(incident_date)
        start_date = date.fromisoformat(policy["effective_date"])
        end_date = date.fromisoformat(policy["expiry_date"])
        cancel_str = policy.get("cancelled_effective_date")
        cancel_date = date.fromisoformat(cancel_str) if cancel_str else None
    except ValueError:
        return {"ok": False, "error_code": "INVALID_DATE", "detail": "Use YYYY-MM-DD"}

    doc_id = policy["document_id"]

    if cancel_date and cancel_date <= inc_date:
        return _coverage_output(policy_number, False, "not_covered", doc_id, "CANCEL-001", "Policy cancelled before incident.")

    if inc_date < start_date or inc_date > end_date:
        return _coverage_output(policy_number, False, "not_covered", doc_id, "PERIOD-001", "Incident is outside policy period.")

    if policy["policy_type"] == "third_party_only":
        return _coverage_output(policy_number, True, "not_covered", doc_id, "TP-OWN-001", "Third-party-only excludes own-vehicle damage.")

    if damage_type in ("wear_and_tear", "engine_failure"):
        return _coverage_output(policy_number, True, "not_covered", doc_id, "WEAR-001", "Wear and tear or mechanical failure is excluded.")

    rule_id = "OD-ACC-001"
    if damage_type == "theft":
        rule_id = "THEFT-001"
    elif damage_type == "fire_damage":
        rule_id = "FIRE-001"

    return _coverage_output(policy_number, True, "needs_review", doc_id, rule_id, "Eligible for preliminary review.")


@tool
def calculate_repair_estimate(damage_type: str, vehicle_type: str, severity: str) -> dict:
    """Calculate a deterministic repair estimate from rate_card.json."""
    rate_card = read_db_file("rate_card.json")

    damage_info = rate_card["damage_types"].get(damage_type)
    multiplier = rate_card["severity_multiplier"].get(severity)

    labour_rate = None
    for v_type, rate in rate_card["labour_rate_per_hour"].items():
        if v_type.lower() == vehicle_type.lower():
            labour_rate = rate
            break

    if not damage_info or labour_rate is None or multiplier is None:
        return {
            "ok": False,
            "error_code": "VALIDATION_ERROR",
            "available_damage_types": list(rate_card["damage_types"].keys()),
            "available_vehicle_types": list(rate_card["labour_rate_per_hour"].keys()),
            "available_severities": list(rate_card["severity_multiplier"].keys()),
        }

    line_items = {}
    parts_total = 0.0
    for part_name, base_cost in damage_info["parts"].items():
        cost = round(base_cost * multiplier, 2)
        line_items[part_name] = cost
        parts_total += cost

    parts_total = round(parts_total, 2)
    labour_total = round(damage_info["labour_hours"] * labour_rate * multiplier, 2)
    tax = round((parts_total + labour_total) * rate_card["tax_rate"], 2)
    grand_total = round(parts_total + labour_total + tax, 2)

    return {
        "ok": True,
        "line_items": line_items,
        "parts": parts_total,
        "labour": labour_total,
        "tax": tax,
        "total": grand_total,
        "currency": rate_card["currency"],
        "assumptions": [
            f"severity_multiplier={multiplier}",
            f"labour_rate={labour_rate}/hr",
            rate_card["calculation_note"],
        ],
    }


TOOLS = [get_claim_details, get_policy_details, lookup_policy_coverage, calculate_repair_estimate]
