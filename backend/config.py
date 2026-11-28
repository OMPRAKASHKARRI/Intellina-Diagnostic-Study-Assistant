"""Central configuration. Values come from environment variables / .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (ROOT / p).resolve()


def _db_url(url: str) -> str:
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith("sqlite:////") and ":memory:" not in url:
        return prefix + str(_path(url[len(prefix):]))
    return url


GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip() or "openai/gpt-oss-20b"
SECRET_KEY = os.getenv("SECRET_KEY", "") or "dev-insecure-secret-change-me"
INSECURE_SECRET = not os.getenv("SECRET_KEY")
DATABASE_URL = _db_url(os.getenv("DATABASE_URL", "sqlite:///./storage/study_app.db"))
CHROMA_DB_PATH = _path(os.getenv("CHROMA_DB_PATH", "./storage/chroma_db"))
UPLOAD_DIR = _path(os.getenv("UPLOAD_DIR", "./storage/uploads"))
CORS_ORIGINS = [o.strip() for o in os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "1440"))
EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "hash")  # hash | sentence-transformers
SEED_DEMO_USER = os.getenv("SEED_DEMO_USER", "true").lower() == "true"

CHUNK_SIZE = 600
CHUNK_OVERLAP = 100
