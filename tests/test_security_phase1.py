"""Phase 1 Critical Security Regression Tests.

Covers:
1. Password reset token exposure prevention and SMTP delivery.
2. Hardcoded JWT secret removal and production startup fail-fast validation.
3. Plan ownership and authorization (GET/PUT/DELETE /plans/{id} & POST /plans/refine).
4. RAG endpoint auth, wildcard deletion prevention, and safe path validation.
"""
import os
import tempfile
import shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.api.deps import get_db
from backend.core.config import (
    Settings,
    resolve_jwt_secret,
    validate_jwt_secret_strength,
    settings as app_settings,
)
from backend.core.security import deliver_password_reset_token, hash_reset_token
from database.session import Base
from database import crud
from rag.config import EMBEDDING_DIMENSION
from rag.embeddings import DeterministicMockEmbeddings
from rag.service import RagService, _validate_doc_id, _is_safe_path


@pytest.fixture
def isolated_client():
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
        yield TestClient(app), TestingLocal
    finally:
        app.dependency_overrides = prev_overrides
        Base.metadata.drop_all(bind=eng)
        eng.dispose()


def _register_user(client: TestClient, username: str, email: str):
    res = client.post("/api/v1/auth/register", json={
        "full_name": f"{username} Full",
        "email": email,
        "username": username,
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    })
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


# -----------------------------------------------------------------------------
# 1. Password Reset Token Exposure & Secure Delivery Tests
# -----------------------------------------------------------------------------

def test_forgot_password_never_exposes_token_in_production(isolated_client, monkeypatch):
    client, TestingLocal = isolated_client
    _register_user(client, "reset_user", "reset_user@example.com")

    monkeypatch.setattr(app_settings, "APP_ENV", "production")
    res_known = client.post("/api/v1/auth/forgot-password", json={"email": "reset_user@example.com"})
    res_unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})

    assert res_known.status_code == 200
    assert res_unknown.status_code == 200
    assert res_known.json().get("reset_token") is None
    assert res_unknown.json().get("reset_token") is None
    assert res_known.json()["message"] == res_unknown.json()["message"]

    # Token in database must be hashed, never raw plaintext
    with TestingLocal() as db:
        u = crud.get_user_by_email(db, "reset_user@example.com")
        assert u is not None and u.reset_token is not None
        assert len(u.reset_token) == 64  # SHA-256 hex digest


def test_forgot_password_does_not_expose_token_outside_pytest(isolated_client, monkeypatch):
    client, _ = isolated_client
    _register_user(client, "non_test_user", "nontest@example.com")

    monkeypatch.setattr(app_settings, "APP_ENV", "development")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("ALLOW_DEV_RESET_TOKEN_RESPONSE", raising=False)

    res = client.post("/api/v1/auth/forgot-password", json={"email": "nontest@example.com"})
    assert res.status_code == 200
    assert res.json().get("reset_token") is None


def test_deliver_password_reset_token_via_smtp(monkeypatch):
    sent_messages = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            self.host = host
            self.port = port

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            pass

        def send_message(self, msg):
            sent_messages.append(msg)

    import smtplib
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(app_settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(app_settings, "SMTP_USER", "mailer@example.com")
    monkeypatch.setattr(app_settings, "SMTP_PASSWORD", "smtp-pass")
    monkeypatch.setattr(app_settings, "SMTP_FROM_EMAIL", "noreply@example.com")

    ok = deliver_password_reset_token("alice@example.com", "raw-token-value-1234567890")
    assert ok is True
    assert len(sent_messages) == 1
    assert sent_messages[0]["To"] == "alice@example.com"
    assert "raw-token-value-1234567890" in sent_messages[0].get_content()


# -----------------------------------------------------------------------------
# 2. Hardcoded JWT Secret Removal & Startup Validation Tests
# -----------------------------------------------------------------------------

def test_hardcoded_and_weak_jwt_secrets_are_rejected():
    with pytest.raises(RuntimeError):
        validate_jwt_secret_strength("super-secret-jwt-signing-key-for-ai-event-planner-local-use")
    with pytest.raises(RuntimeError):
        validate_jwt_secret_strength("short-key")
    with pytest.raises(RuntimeError):
        validate_jwt_secret_strength("a" * 40)


def test_production_requires_explicit_strong_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setenv("APP_ENV", "production")

    with pytest.raises(RuntimeError):
        resolve_jwt_secret()

    prod_settings = Settings(APP_ENV="production", JWT_SECRET="a" * 32)
    with pytest.raises(RuntimeError):
        prod_settings.validate_security()

    strong = "X9#mK2$pQ7!vL4&nR8*wZ1@tB6^yH3%jD5"
    monkeypatch.setenv("JWT_SECRET", strong)
    assert resolve_jwt_secret() == strong


def test_dev_jwt_secret_is_ephemeral_and_strong(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.setenv("APP_ENV", "development")
    secret = resolve_jwt_secret()
    assert len(secret) >= 32
    assert secret != "super-secret-jwt-signing-key-for-ai-event-planner-local-use"


# -----------------------------------------------------------------------------
# 3. Plan Ownership & Authorization Tests
# -----------------------------------------------------------------------------

def test_plan_endpoints_require_auth_and_enforce_ownership(isolated_client):
    client, _ = isolated_client
    headers_a, _ = _register_user(client, "owner_a", "owner_a@example.com")
    headers_b, _ = _register_user(client, "attacker_b", "attacker_b@example.com")

    # User A creates an event and a plan
    evt_res = client.post("/api/v1/events", json={
        "name": "Owner A Gala",
        "type": "Wedding",
        "location": "Jaipur",
        "date": "2030-11-11",
        "guests": 100,
        "budget": 300000.0,
        "currency": "₹",
    }, headers=headers_a)
    assert evt_res.status_code == 201
    event_id = evt_res.json()["id"]

    plan_payload = {
        "overview": ["Private overview"],
        "theme": "Private Royal Theme",
        "concept": ["Private concept"],
        "palette": [{"name": "Gold", "hex": "#D4AF37"}],
        "decoration": ["Private decor"],
        "venue_guidance": ["Private venue"],
        "catering": ["Private catering"],
        "entertainment": ["Private music"],
        "schedule": ["7:00 PM - Arrival"],
        "checklist": ["Confirm hall"],
        "invitation": "Private invitation",
        "cost_estimates": {"Venue": 300000.0},
        "saving_tips": ["Negotiate early"],
        "source": "live",
    }
    plan_res = client.post(f"/api/v1/events/{event_id}/plans", json=plan_payload, headers=headers_a)
    assert plan_res.status_code == 201
    plan_id = plan_res.json()["id"]

    # Unauthenticated requests -> 401
    assert client.get(f"/api/v1/plans/{plan_id}").status_code == 401
    assert client.put(f"/api/v1/plans/{plan_id}", json={"theme": "Tampered"}).status_code == 401
    assert client.delete(f"/api/v1/plans/{plan_id}").status_code == 401
    assert client.post("/api/v1/plans/refine", json={
        "current_plan": plan_payload,
        "event": {"id": event_id, "name": "Owner A Gala", "budget": 300000.0},
        "instruction": "Reduce decor cost",
    }).status_code == 401

    # User B (non-owner) -> 403 Forbidden without leaking data
    get_b = client.get(f"/api/v1/plans/{plan_id}", headers=headers_b)
    assert get_b.status_code == 403
    assert "Private Royal Theme" not in get_b.text

    put_b = client.put(f"/api/v1/plans/{plan_id}", json={"theme": "Hacked"}, headers=headers_b)
    assert put_b.status_code == 403

    del_b = client.delete(f"/api/v1/plans/{plan_id}", headers=headers_b)
    assert del_b.status_code == 403

    refine_b = client.post("/api/v1/plans/refine", json={
        "current_plan": plan_payload,
        "event": {"name": "Owner A Gala", "budget": 300000.0},
        "instruction": "Change theme",
        "event_id": event_id,
        "plan_id": plan_id,
    }, headers=headers_b)
    assert refine_b.status_code == 403

    # Non-existent plan -> 404
    assert client.get("/api/v1/plans/nonexistent-plan-id", headers=headers_a).status_code == 404

    # Owner A succeeds on GET, PUT, refine, and DELETE
    assert client.get(f"/api/v1/plans/{plan_id}", headers=headers_a).status_code == 200
    assert client.put(f"/api/v1/plans/{plan_id}", json={"theme": "Updated Royal Theme"}, headers=headers_a).status_code == 200
    assert client.post("/api/v1/plans/refine", json={
        "current_plan": plan_payload,
        "event": {"name": "Owner A Gala", "budget": 300000.0, "type": "Wedding", "guests": 100, "location": "Jaipur"},
        "instruction": "Reduce decoration costs by 10%",
        "event_id": event_id,
        "plan_id": plan_id,
    }, headers=headers_a).status_code == 200
    assert client.delete(f"/api/v1/plans/{plan_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/v1/plans/{plan_id}", headers=headers_a).status_code == 404


# -----------------------------------------------------------------------------
# 4. RAG Endpoint Auth, Wildcard Prevention & Path Security Tests
# -----------------------------------------------------------------------------

def test_rag_mutating_endpoints_require_auth_and_block_wildcards(isolated_client, monkeypatch):
    client, _ = isolated_client
    headers, _ = _register_user(client, "rag_admin", "rag_admin@example.com")

    temp_dir = tempfile.mkdtemp(prefix="sec_rag_")
    docs_dir = Path(temp_dir) / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    try:
        test_rag = RagService(
            persist_directory=str(Path(temp_dir) / "chroma"),
            collection_name="sec_rag_col",
            embedding_function=DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION),
            documents_dir=docs_dir,
        )
        monkeypatch.setattr("backend.api.v1.endpoints.rag.default_rag_service", test_rag)

        # Unauthenticated ingest/upload/delete -> 401
        assert client.post("/api/v1/rag/ingest", json={"title": "T", "content": "Body", "category": "catering"}).status_code == 401
        assert client.post("/api/v1/rag/upload", files={"file": ("a.txt", b"hello", "text/plain")}, data={"category": "catering"}).status_code == 401
        assert client.delete("/api/v1/rag/documents/some_doc_id").status_code == 401

        # Authenticated ingest works
        res_ing = client.post("/api/v1/rag/ingest", json={
            "title": "Protected Catering Guide",
            "content": "Jain meal segregation checklist and portion estimates.",
            "category": "catering",
        }, headers=headers)
        assert res_ing.status_code == 200
        doc_id = res_ing.json()["doc_id"]
        assert any(docs_dir.iterdir())

        # Wildcard deletion attempt must be rejected (400) and preserve files!
        res_wild = client.delete("/api/v1/rag/documents/*", headers=headers)
        assert res_wild.status_code == 400
        assert any(docs_dir.iterdir()), "Wildcard delete must NOT remove any files!"

        res_qmark = client.delete("/api/v1/rag/documents/doc%3F", headers=headers)
        assert res_qmark.status_code == 400
        assert any(docs_dir.iterdir())

        # Search and status remain accessible
        assert client.get("/api/v1/rag/status").status_code == 200
        res_search = client.post("/api/v1/rag/search", json={"query": "Jain meal", "top_k": 2})
        assert res_search.status_code == 200
        assert res_search.json()["results_count"] >= 1

        # Exact authenticated delete removes target doc cleanly
        assert client.delete(f"/api/v1/rag/documents/{doc_id}", headers=headers).status_code == 200
    finally:
        import gc
        gc.collect()
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_rag_doc_id_and_safe_path_validation():
    for bad_id in ["", "*", "*.txt", "doc*", "doc?", "a[0]", "../secret", "a/b", "a\\b", ".hidden"]:
        with pytest.raises(ValueError):
            _validate_doc_id(bad_id)

    assert _validate_doc_id("catering_guide_743a8417dc135ea9") == "catering_guide_743a8417dc135ea9"

    # Sibling-prefix directory bypass must be rejected (e.g. data_evil vs data)
    base_dir = Path("data").resolve()
    evil_sibling = Path(str(base_dir) + "_evil") / "secret.txt"
    assert _is_safe_path(evil_sibling, allowed_dirs=[base_dir]) is False
    assert _is_safe_path(base_dir / "rag_documents" / "test.txt", allowed_dirs=[base_dir]) is True
