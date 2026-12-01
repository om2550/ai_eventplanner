"""FastAPI Application entrypoint for AI Event Planner Backend."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.core.config import settings
from backend.api.v1.router import api_router
from utils.maps import MapsError
from database.session import init_db

logger = logging.getLogger("backend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler: validate security config and initialize SQLite/RAG safely."""
    import os
    settings.validate_security()

    if os.getenv("TESTING") == "1":
        yield
        return

    try:
        init_db()
        logger.info("SQLite database tables initialized successfully.")
    except Exception as exc:
        logger.error("Failed to initialize database tables: %s", exc)

    try:
        from rag.service import default_rag_service
        stats = default_rag_service.get_status()
        if stats.get("total_chunks", 0) == 0:
            logger.info("Chroma collection is empty; auto-seeding sample knowledge documents...")
            default_rag_service.seed_knowledge_base_directory("knowledge_base")
    except Exception as exc:
        logger.warning("RAG auto-seed notice on startup: %s", exc)

    yield


import logging as _logging
from fastapi import Request as _Request
from fastapi.responses import JSONResponse as _JSONResponse
from backend.core.logging_config import configure_logging as _configure_logging, redact_secrets as _redact_secrets

_configure_logging()
_app_logger = _logging.getLogger("backend.main")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="FastAPI Backend for AI Event Planner — events, planning, budget, Google Maps, and PDF export.",
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: _Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(self), camera=(), microphone=()")
    if "/auth/" in request.url.path:
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: _Request, exc: Exception):
    _app_logger.error(
        "Unhandled exception on %s %s (%s): %s",
        request.method,
        request.url.path,
        type(exc).__name__,
        _redact_secrets(str(exc)),
    )
    return _JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Please try again later."},
    )


@app.exception_handler(MapsError)
async def maps_error_handler(request: Request, exc: MapsError):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


# Mount routes at both /api and /api/v1 for clean API versioning and full specification compliance
app.include_router(api_router, prefix="/api")
app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["Root"])
def root_endpoint():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs" if settings.docs_enabled else None,
        "health": "/api/health",
    }
