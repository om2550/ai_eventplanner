"""Phase 3 Production Readiness, Logging, Health, Storage, Backup & Security Tests."""
from __future__ import annotations

import asyncio
import importlib
import logging
from pathlib import Path
import sqlite3
import typing

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

import config as root_config
from ai import llm as ai_llm
from backend.api.deps import get_db
from backend.core.config import Settings, settings as app_settings
from backend.core.logging_config import SecretSanitizingFilter, configure_logging, redact_secrets
from backend.main import app, unhandled_exception_handler
from database.backup import create_sqlite_backup, restore_sqlite_backup, verify_sqlite_integrity
from database.session import Base
from rag import config as rag_config


@pytest.fixture
def isolated_phase3_client():
    """Provide FastAPI TestClient backed by an isolated in-memory SQLite database."""
    prev_overrides = app.dependency_overrides.copy()
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)

    def _override_db():
        db = TestingLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides = prev_overrides
        Base.metadata.drop_all(bind=eng)
        eng.dispose()


def test_ai_llm_type_hints_and_error_sanitation():
    """Ensure ai.llm annotations resolve eagerly (Python <=3.13 safety) and sanitize 404/auth errors."""
    hints = typing.get_type_hints(ai_llm.get_gemini_llm)
    assert hints["kwargs"] is typing.Any
    assert hints["return"].__name__ == "ChatGoogleGenerativeAI"

    assert "model is unavailable" in ai_llm.friendly_langchain_error(RuntimeError("404 NOT_FOUND: model removed")).lower()
    assert "authorization failed" in ai_llm.friendly_langchain_error(RuntimeError("403 PERMISSION_DENIED")).lower()
    assert "quota" in ai_llm.friendly_langchain_error(RuntimeError("429 RESOURCE_EXHAUSTED")).lower()
    sanitized = ai_llm.friendly_langchain_error(RuntimeError("key=AIzaSyFakeSecretValue1234567890"))
    assert "AIzaSyFakeSecretValue" not in sanitized


def test_persistent_storage_paths_anchored_to_project_root(monkeypatch, tmp_path):
    """Relative storage paths resolve against PROJECT_ROOT even when CWD changes."""
    monkeypatch.chdir(tmp_path)
    assert Path(root_config.resolve_storage_path("data/chroma", "data/chroma")) == (root_config.PROJECT_ROOT / "data" / "chroma").resolve()
    assert Path(rag_config.CHROMA_PERSIST_DIRECTORY).is_absolute()
    assert Path(rag_config.RAG_DOCUMENTS_DIR).is_absolute()
    assert Path(root_config.LOG_DIR).is_absolute()
    assert Path(root_config.BACKUP_DIR).is_absolute()


def test_gemini_model_env_configurable(monkeypatch):
    """GEMINI_MODEL can be overridden via environment variable without code edits."""
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    reloaded = importlib.reload(root_config)
    try:
        assert reloaded.GEMINI_MODEL == "gemini-2.5-flash"
    finally:
        monkeypatch.delenv("GEMINI_MODEL", raising=False)
        importlib.reload(root_config)


def test_secret_sanitizing_log_filter_and_file_logging(tmp_path):
    """SecretSanitizingFilter strips tokens/keys before logs hit console or rotating log files."""
    sample = "Authorization=Bearer eyJhbGciOi.payload.sig api_key=AIzaSyTestSecretKey1234567890 reset_token=abc123"
    scrubbed = redact_secrets(sample)
    assert "eyJhbGciOi" not in scrubbed
    assert "AIzaSyTestSecretKey" not in scrubbed
    assert "abc123" not in scrubbed
    assert "[REDACTED" in scrubbed

    log_dir = tmp_path / "logs"
    logger = logging.getLogger("phase3.test.sanitizer")
    record = logging.LogRecord("phase3.test", logging.ERROR, __file__, 1, "Token Bearer supersecrettoken123 failed", (), None)
    assert SecretSanitizingFilter().filter(record) is True
    assert "supersecrettoken123" not in record.getMessage()

    root = logging.getLogger()
    before_handlers = list(root.handlers)
    try:
        configure_logging(level="INFO", log_dir=log_dir, enable_file_logging=True)
        logger.info("Test event with key AIzaSySecretKey987654321012345")
        for h in root.handlers:
            h.flush()
        log_file = log_dir / "app.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "AIzaSySecretKey987654321012345" not in content
        assert "[REDACTED_GOOGLE_KEY]" in content
    finally:
        for h in list(root.handlers):
            if h not in before_handlers:
                root.removeHandler(h)
                h.close()


def test_health_and_security_headers(isolated_phase3_client, monkeypatch):
    """Verify enhanced /api/v1/health dependency reporting, security headers, and prod HSTS."""
    res = isolated_phase3_client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["app"] == app_settings.APP_NAME
    assert body["dependencies"]["sqlite"]["status"] == "ok"
    assert "chromadb" in body["dependencies"]

    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    # Auth endpoints must send Cache-Control: no-store
    auth_res = isolated_phase3_client.get("/api/v1/auth/me")
    assert auth_res.status_code == 401
    assert auth_res.headers.get("Cache-Control") == "no-store"

    # Production mode adds HSTS header and Settings disables docs unless enabled
    monkeypatch.setattr(app_settings, "APP_ENV", "production")
    monkeypatch.setattr(app_settings, "ENABLE_API_DOCS", False)
    prod_res = isolated_phase3_client.get("/api/v1/health")
    assert "max-age=31536000" in (prod_res.headers.get("Strict-Transport-Security") or "")

    prod_settings = Settings(
        APP_ENV="production",
        ENABLE_API_DOCS=False,
        JWT_SECRET="prod-secret-key-with-more-than-32-characters-123456",
    )
    assert prod_settings.is_production is True
    assert prod_settings.docs_enabled is False


def test_unhandled_exception_handler_hides_stack_trace():
    """Global exception handler returns generic 500 JSON without leaking internal stack traces."""
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/boom",
        "headers": [],
        "query_string": b"",
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
        "scheme": "http",
    }
    req = Request(scope)
    resp = asyncio.run(unhandled_exception_handler(req, RuntimeError("secret db path /var/private/secret.db")))
    assert resp.status_code == 500
    assert resp.body == b'{"detail":"Internal server error. Please try again later."}'


def test_wal_safe_sqlite_backup_and_restore_roundtrip(tmp_path):
    """Backup captures WAL-mode writes consistently, detects tampering, and restores verified data."""
    source_db = tmp_path / "source.db"
    backup_dir = tmp_path / "backups"

    conn = sqlite3.connect(str(source_db))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("CREATE TABLE sample_events (id INTEGER PRIMARY KEY, title TEXT NOT NULL);")
    conn.execute("INSERT INTO sample_events (title) VALUES ('Annual Summit');")
    conn.execute("INSERT INTO sample_events (title) VALUES ('Product Launch');")
    conn.commit()
    conn.close()

    backup_info = create_sqlite_backup(db_path=source_db, backup_dir=backup_dir, label="test")
    backup_file = Path(backup_info["backup_path"])
    assert backup_file.exists()
    assert Path(backup_info["sha256_path"]).exists()
    assert backup_info["integrity"] == "ok"
    assert backup_info["table_counts"]["sample_events"] == 2

    integrity = verify_sqlite_integrity(backup_file)
    assert integrity["integrity"] == "ok"

    # Mutate live target to simulate data loss / accidental deletion
    conn_mut = sqlite3.connect(str(source_db))
    conn_mut.execute("DELETE FROM sample_events;")
    conn_mut.commit()
    conn_mut.close()

    restored = restore_sqlite_backup(backup_file, target_db_path=source_db, create_safety_copy=True)
    assert restored["integrity"] == "ok"
    assert restored["table_counts"]["sample_events"] == 2
    assert restored["safety_backup_path"] is not None
    assert Path(restored["safety_backup_path"]).exists()

    # Checksum mismatch protection blocks corrupted backup restores
    Path(backup_info["sha256_path"]).write_text("0" * 64 + "  tampered.db\n", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        restore_sqlite_backup(backup_file, target_db_path=source_db)
