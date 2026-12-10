ROLE_ACCESS = {
    "claims_officer": ["shared", "claims_officer"],
    "claims_reviewer": ["shared", "claims_officer", "claims_reviewer"],
}


def allowed_access_levels(role: str | None) -> list[str]:
    if not role:
        return []
    return ROLE_ACCESS.get(role, [])


def build_chroma_filter(
    source_types: list[str] | None = None,
    role: str | None = None,
    department: str | None = None,
    version: str | None = None,
    effective_date: str | None = None,
    enforce_role: bool = False,
) -> tuple[dict | None, bool]:
    conditions = []

    if enforce_role or role is not None:
        levels = allowed_access_levels(role)
        if not levels:
            return None, False
        conditions.append({"access_level": {"$in": levels}})

    if source_types:
        conditions.append({"source_type": {"$in": source_types}})
    if department:
        conditions.append({"department": department})
    if version:
        conditions.append({"version": version})
    if effective_date:
        conditions.append({"effective_date": effective_date})

    if not conditions:
        return None, True
    if len(conditions) == 1:
        return conditions[0], True
    return {"$and": conditions}, True
