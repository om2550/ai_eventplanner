"""Environment-backed settings. Secret values are never logged or rendered."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
PROJECT_ROOT = Path(__file__).resolve().parent


def resolve_storage_path(raw_value: str | None, default_relative: str) -> str:
    """Anchor relative storage paths to PROJECT_ROOT so restarts from any cwd persist identically."""
    cleaned = (raw_value or default_relative).strip() or default_relative
    path = Path(cleaned)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return str(path.resolve())


APP_ENV = (os.getenv("APP_ENV") or os.getenv("ENV") or "development").strip().lower()
IS_PRODUCTION = APP_ENV in ("prod", "production")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
# Server-side restricted key for Places, Geocoding, and Routes web services.
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
# Separate browser-restricted key. It is visible in the Maps Embed URL by design.
GOOGLE_MAPS_BROWSER_KEY = os.getenv("GOOGLE_MAPS_BROWSER_KEY", "").strip()

# Backend API Base URL
BACKEND_API_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000").strip().rstrip("/")

GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2").strip()
CHROMA_PERSIST_DIRECTORY = resolve_storage_path(os.getenv("CHROMA_PERSIST_DIRECTORY"), "data/chroma")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "event_planner_knowledge").strip()
RAG_DOCUMENTS_DIR = resolve_storage_path(os.getenv("RAG_DOCUMENTS_DIR"), "data/rag_documents")
LOG_DIR = resolve_storage_path(os.getenv("LOG_DIR"), "data/logs")
LOG_LEVEL = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
BACKUP_DIR = resolve_storage_path(os.getenv("BACKUP_DIR"), "data/backups")

