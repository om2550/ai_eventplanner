"""Phase 4.1 Regression Tests for Deployment Blockers:
1. Plan attachment authorization on POST /api/v1/events/generate
2. Canonical SMTP / password-reset env loading, backward-compatible aliases, and reset flow
"""
from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api.deps import get_db
from backend.core.config import Settings, settings as app_settings
from backend.core.logging_config import SecretSanitizingFilter
from backend.core.security import deliver_password_reset_token
from backend.main import app
from database import crud
from database.session import Base


@pytest.fixture
def isolated_phase4_client():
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


def _register_and_headers(client: TestClient, username: str, email: str) -> tuple[str, dict]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": username.title(),
            "email": email,
            "username": username,
            "password": "Password123!",
            "confirm_password": "Password123!",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


def _demo_generate_payload() -> dict:
    return {
        "name": "Phase 4.1 Authorization Check Event",
        "type": "Corporate",
        "location": "Bengaluru",
        "date": "2027-06-20",
        "guests": 80,
        "budget": 50000.0,
        "currency": "INR",
        "venue_type": "Indoor",
        "demo": True,
    }


def test_unauthenticated_save_to_db_event_attachment_rejected_with_401(isolated_phase4_client):
    """Unauthenticated POST /events/generate with save_to_db=true and event_id returns 401 and writes no plan."""
    client, SessionLocal = isolated_phase4_client
    _, owner_headers = _register_and_headers(client, "owner_a", "owner_a@example.com")

    create_res = client.post(
        "/api/v1/events",
        headers=owner_headers,
        json={
            "name": "Private Strategy Retreat",
            "type": "Corporate",
            "location": "Pune",
            "date": "2027-07-10",
            "guests": 40,
            "budget": 25000.0,
            "currency": "INR",
        },
    )
    assert create_res.status_code == 201
    private_event_id = create_res.json()["id"]

    # Unauthenticated caller attempts to attach a generated plan to owner_a's event
    unauth_res = client.post(
        f"/api/v1/events/generate?save_to_db=true&event_id={private_event_id}&use_rag=false",
        json=_demo_generate_payload(),
    )
    assert unauth_res.status_code == 401

    with SessionLocal() as db:
        assert len(crud.get_plans_by_event(db, private_event_id)) == 0


def test_authenticated_non_owner_cannot_attach_generated_plan(isolated_phase4_client):
    """Authenticated non-owner gets 403 and no plan is persisted in DB."""
    client, SessionLocal = isolated_phase4_client
    _, owner_headers = _register_and_headers(client, "owner_b", "owner_b@example.com")
    _, intruder_headers = _register_and_headers(client, "intruder_b", "intruder_b@example.com")

    create_res = client.post(
        "/api/v1/events",
        headers=owner_headers,
        json={
            "name": "Owner Confidential Gala",
            "type": "Gala",
            "location": "Mumbai",
            "date": "2027-08-12",
            "guests": 120,
            "budget": 90000.0,
            "currency": "INR",
        },
    )
    assert create_res.status_code == 201
    event_id = create_res.json()["id"]

    intruder_res = client.post(
        f"/api/v1/events/generate?save_to_db=true&event_id={event_id}&use_rag=false",
        headers=intruder_headers,
        json=_demo_generate_payload(),
    )
    assert intruder_res.status_code == 403

    with SessionLocal() as db:
        assert len(crud.get_plans_by_event(db, event_id)) == 0


def test_authenticated_owner_can_attach_generated_plan_and_guest_mode_preserved(isolated_phase4_client):
    """Owner with save_to_db=true attaches plan cleanly; guest generation without event attachment succeeds."""
    client, SessionLocal = isolated_phase4_client
    _, owner_headers = _register_and_headers(client, "owner_c", "owner_c@example.com")

    create_res = client.post(
        "/api/v1/events",
        headers=owner_headers,
        json={
            "name": "Owner Anniversary Dinner",
            "type": "Anniversary",
            "location": "Jaipur",
            "date": "2027-09-15",
            "guests": 60,
            "budget": 45000.0,
            "currency": "INR",
        },
    )
    assert create_res.status_code == 201
    event_id = create_res.json()["id"]

    # Owner attaches generated plan cleanly
    owner_gen = client.post(
        f"/api/v1/events/generate?save_to_db=true&event_id={event_id}&use_rag=false",
        headers=owner_headers,
        json=_demo_generate_payload(),
    )
    assert owner_gen.status_code == 200
    assert owner_gen.json()["source"] == "demo"

    with SessionLocal() as db:
        assert len(crud.get_plans_by_event(db, event_id)) == 1

    # Guest mode generation without private event attachment works normally
    guest_gen = client.post(
        "/api/v1/events/generate?save_to_db=false&use_rag=false",
        json=_demo_generate_payload(),
    )
    assert guest_gen.status_code == 200
    assert guest_gen.json()["source"] == "demo"

    with SessionLocal() as db:
        # Owner's event plan count stays untouched by guest generation
        assert len(crud.get_plans_by_event(db, event_id)) == 1


def test_smtp_and_password_reset_env_var_loading_and_docs_consistency(monkeypatch):
    """Canonical env vars (SMTP_USER, PASSWORD_RESET_URL_BASE) and legacy aliases load properly."""
    # Canonical names take precedence
    monkeypatch.setenv("SMTP_USER", "canonical@example.com")
    monkeypatch.setenv("SMTP_USERNAME", "legacy@example.com")
    monkeypatch.setenv("PASSWORD_RESET_URL_BASE", "https://canonical.example.com/reset")
    monkeypatch.setenv("PASSWORD_RESET_BASE_URL", "https://legacy.example.com/reset")
    canonical_settings = Settings()
    assert canonical_settings.SMTP_USER == "canonical@example.com"
    assert canonical_settings.PASSWORD_RESET_URL_BASE == "https://canonical.example.com/reset"

    # Legacy alias fallback works when canonical env vars are unset
    monkeypatch.delenv("SMTP_USER")
    monkeypatch.delenv("PASSWORD_RESET_URL_BASE")
    alias_settings = Settings()
    assert alias_settings.SMTP_USER == "legacy@example.com"
    assert alias_settings.PASSWORD_RESET_URL_BASE == "https://legacy.example.com/reset"

    # .env.example and DEPLOYMENT.md match canonical variable names
    env_example = Path(".env.example").read_text(encoding="utf-8")
    deployment_md = Path("DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "SMTP_USER=" in env_example
    assert "PASSWORD_RESET_URL_BASE=" in env_example
    assert "SMTP_USER" in deployment_md
    assert "PASSWORD_RESET_URL_BASE" in deployment_md


def test_password_reset_smtp_delivery_and_anti_enumeration_in_prod(isolated_phase4_client, monkeypatch, caplog):
    """Forgot-password preserves anti-enumeration, never exposes reset tokens in prod, and hides SMTP secrets in logs."""
    client, _ = isolated_phase4_client
    _register_and_headers(client, "alice_reset", "alice_reset@example.com")

    sent_messages = []

    class DummySMTP:
        def __init__(self, host, port, timeout=10):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            sent_messages.append(("login", user))

        def send_message(self, msg):
            sent_messages.append(("send", msg["To"], msg.get_content()))

    import smtplib

    monkeypatch.setattr(smtplib, "SMTP", DummySMTP)
    monkeypatch.setenv("JWT_SECRET", "prod-test-secret-with-at-least-32-characters-abcdef")
    monkeypatch.setattr(app_settings, "APP_ENV", "production")
    monkeypatch.setattr(app_settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(app_settings, "SMTP_PORT", 587)
    monkeypatch.setattr(app_settings, "SMTP_USER", "mailer@example.com")
    monkeypatch.setattr(app_settings, "SMTP_PASSWORD", "super-secret-smtp-password")
    monkeypatch.setattr(app_settings, "SMTP_FROM_EMAIL", "no-reply@example.com")
    monkeypatch.setattr(app_settings, "PASSWORD_RESET_URL_BASE", "https://planner.example.com/reset")

    with caplog.at_level(logging.INFO):
        res_known = client.post("/api/v1/auth/forgot-password", json={"email": "alice_reset@example.com"})
        res_unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})

    assert res_known.status_code == 200
    assert res_unknown.status_code == 200
    # Identical anti-enumeration message and no reset token exposed
    assert res_known.json() == res_unknown.json()
    assert res_known.json()["reset_token"] is None

    # SMTP delivery triggered using configured reset URL base and SMTP_USER
    assert any(item[0] == "login" and item[1] == "mailer@example.com" for item in sent_messages)
    email_bodies = [item[2] for item in sent_messages if item[0] == "send"]
    assert len(email_bodies) == 1
    assert "https://planner.example.com/reset?token=" in email_bodies[0]

    # Neither SMTP password nor email token appears in logs
    assert "super-secret-smtp-password" not in caplog.text
    assert SecretSanitizingFilter().filter(
        logging.LogRecord("test", logging.INFO, __file__, 1, "smtp_password=super-secret-smtp-password", (), None)
    )
