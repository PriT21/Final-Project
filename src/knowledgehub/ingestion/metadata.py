import json
from pathlib import Path

from knowledgehub.config.settings import get_settings

REQUIRED_METADATA_FIELDS = ("document_id", "source_type", "title", "version", "department", "access_level")


def load_metadata_map(settings=None) -> dict[str, dict]:
    cfg = settings or get_settings()
    meta_path = cfg.project_root / "data" / "metadata" / "document_metadata.json"
    rows = json.loads(meta_path.read_text(encoding="utf-8"))

    meta_by_name = {}
    for row in rows:
        name = Path(row["file_pdf"]).name
        clean_meta = {}
        for k, v in row.items():
            if k not in {"file_pdf", "file_txt_mirror"} and v is not None:
                clean_meta[k] = v
        meta_by_name[name] = clean_meta
    return meta_by_name


def validate_metadata(docs):
    valid, errors = [], []
    for doc in docs:
        meta = doc.metadata
        source = meta.get("source", meta.get("document_id", "unknown"))
        if not doc.page_content.strip():
            errors.append({"source": source, "reason": "Empty document content"})
            continue

        missing = []
        for field in REQUIRED_METADATA_FIELDS:
            if not meta.get(field):
                missing.append(field)
        if missing:
            errors.append({"source": source, "reason": f"Missing metadata: {', '.join(missing)}"})
            continue
        valid.append(doc)
    return valid, errors
