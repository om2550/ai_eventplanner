"""Configuration settings and constants for ChromaDB and Google Gemini embeddings."""
import os
from pathlib import Path
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()

# Embedding Model Configuration
# Note: gemini-embedding-2 is evaluated and verified with langchain-google-genai
GEMINI_EMBEDDING_MODEL: str = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2").strip()
MOCK_EMBEDDING_MODEL_NAME: str = "deterministic-mock-embeddings"
EMBEDDING_DIMENSION: int = 3072

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_project_path(raw_value: Optional[str], default_relative: str) -> Path:
    """Resolve a configured storage path relative to PROJECT_ROOT when not absolute."""
    cleaned = (raw_value or default_relative).strip() or default_relative
    candidate = Path(cleaned)
    if not candidate.is_absolute():
        candidate = _PROJECT_ROOT / candidate
    return candidate.resolve()


# ChromaDB Persistence Directory and Collection Settings
CHROMA_PERSIST_DIRECTORY: str = str(resolve_project_path(os.getenv("CHROMA_PERSIST_DIRECTORY"), "data/chroma"))
CHROMA_MOCK_PERSIST_DIRECTORY: str = str(resolve_project_path(os.getenv("CHROMA_MOCK_PERSIST_DIRECTORY"), "data/chroma_mock"))
CHROMA_COLLECTION_NAME: str = os.getenv("CHROMA_COLLECTION_NAME", "event_planner_knowledge").strip()

# Persistent Raw Document Storage Directory
RAG_DOCUMENTS_DIR: Path = resolve_project_path(os.getenv("RAG_DOCUMENTS_DIR"), "data/rag_documents")
RAG_DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)

# Ingestion Security and Validation Settings
MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB maximum file upload limit
SUPPORTED_EXTENSIONS: List[str] = [".txt", ".md", ".markdown", ".pdf", ".docx"]

# MIME types for download and preview
MIME_TYPE_MAPPING: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".markdown": "text/markdown; charset=utf-8",
}

# Text Chunking Settings
DEFAULT_CHUNK_SIZE: int = 800
DEFAULT_CHUNK_OVERLAP: int = 150

# Supported Knowledge Base Categories
SUPPORTED_CATEGORIES: List[str] = [
    "event_planning",
    "venue_information",
    "catering",
    "decoration",
    "budgeting",
    "event_checklists",
]
