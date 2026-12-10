from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader

from knowledgehub.config.settings import get_settings
from knowledgehub.ingestion.metadata import load_metadata_map


def load_documents(source_dir=None, file_paths=None):
    cfg = get_settings()
    meta_by_name = load_metadata_map(cfg)

    base = Path(source_dir) if source_dir else cfg.data_raw_dir
    if file_paths:
        paths = []
        for p in file_paths:
            paths.append(Path(p))
    else:
        paths = sorted(base.rglob("*.pdf"))

    docs = []
    for path in paths:
        loader = PyPDFLoader(str(path)) if path.suffix.lower() == ".pdf" else TextLoader(str(path), encoding="utf-8")
        for doc in loader.load():
            meta = {"source": path.name, "page": doc.metadata.get("page", 0) + 1}
            meta.update(meta_by_name.get(path.name, {}))
            cleaned_lines = []
            for line in doc.page_content.splitlines():
                stripped = line.strip()
                if stripped:
                    cleaned_lines.append(stripped)
            doc.page_content = "\n".join(cleaned_lines)
            doc.metadata = meta
            docs.append(doc)
    return docs
