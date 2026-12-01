"""Health check endpoint with lightweight SQLite and ChromaDB dependency readiness."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.core.config import settings
from config import APP_ENV
from database.session import engine

router = APIRouter()


def _check_sqlite() -> dict:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1")).scalar()
            journal_row = conn.execute(text("PRAGMA journal_mode")).fetchone()
            journal_mode = str(journal_row[0]).lower() if journal_row else "unknown"
        return {"status": "ok", "journal_mode": journal_mode}
    except Exception as exc:
        return {"status": "error", "error": type(exc).__name__}


def _check_chromadb() -> dict:
    try:
        from rag.service import default_rag_service

        rag_status = default_rag_service.get_status()
        chunks = rag_status.get("total_chunks", 0)
        documents = rag_status.get("total_documents", 0)
        return {
            "status": "ok" if rag_status.get("status") in ("healthy", "ok") else "degraded",
            "chunks": int(chunks) if isinstance(chunks, int) else 0,
            "documents": int(documents) if isinstance(documents, int) else 0,
        }
    except Exception as exc:
        return {"status": "unavailable", "error": type(exc).__name__}


@router.get("/health", summary="Service health status")
def health_check():
    sqlite_status = _check_sqlite()
    chroma_status = _check_chromadb()
    db_healthy = sqlite_status.get("status") == "ok"

    payload = {
        "status": "healthy" if db_healthy else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": APP_ENV,
        "dependencies": {
            "sqlite": sqlite_status,
            "chromadb": chroma_status,
        },
    }
    return JSONResponse(status_code=200 if db_healthy else 503, content=payload)
