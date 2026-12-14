from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    project_root: Path
    data_raw_dir: Path
    data_synthetic_db_dir: Path
    data_evaluation_dir: Path
    chroma_persist_dir: Path
    chroma_collection_name: str
    gemini_api_key: str
    gemini_model: str
    gemini_embedding_model: str
    chunk_size: int
    chunk_overlap: int
    retrieval_method: str


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    chroma_rel = os.getenv("CHROMA_PERSIST_DIR", "storage/chroma_db")
    chroma_path = Path(chroma_rel)
    if not chroma_path.is_absolute():
        chroma_path = PROJECT_ROOT / chroma_path

    return Settings(
        project_root=PROJECT_ROOT,
        data_raw_dir=PROJECT_ROOT / "data" / "raw",
        data_synthetic_db_dir=PROJECT_ROOT / "data" / "synthetic_db",
        data_evaluation_dir=PROJECT_ROOT / "data" / "evaluation",
        chroma_persist_dir=chroma_path,
        chroma_collection_name=os.getenv("CHROMA_COLLECTION_NAME", "knowledgehub_claims"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        gemini_embedding_model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
        chunk_size=int(os.getenv("CHUNK_SIZE", "500")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "80")),
        retrieval_method=os.getenv("RETRIEVAL_METHOD", "dense"),
    )
