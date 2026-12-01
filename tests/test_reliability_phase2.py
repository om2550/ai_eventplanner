"""Phase 2 Reliability, Compatibility, Isolation, Fallback Transparency, and Rate-Limiting Tests."""
import os
import tempfile
import shutil
import threading
import typing
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.api.deps import get_db
from backend.core.config import Settings, settings as app_settings
from backend.core.rate_limit import rate_limiter
from backend.core.security import hash_password, verify_password
from backend.api.v1.endpoints import checklists as checklists_mod
from database.session import Base, set_sqlite_pragma
from database import crud
from sqlalchemy import event as sa_event


@pytest.fixture
def isolated_phase2_client():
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


def _register(client: TestClient, username: str, email: str):
    res = client.post("/api/v1/auth/register", json={
        "full_name": f"{username} Name",
        "email": email,
        "username": username,
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    })
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}, res.json()["user"]


# -----------------------------------------------------------------------------
# 1 & 4. Checklist Compatibility, CRUD, and Autosave Payload Alignment
# -----------------------------------------------------------------------------

def test_checklist_module_type_hints_resolve_python_313_compat():
    """Verify Optional is explicitly imported so typing.get_type_hints works on Python <=3.13."""
    assert hasattr(checklists_mod, "Optional")
    hints = typing.get_type_hints(checklists_mod._verify_event_access)
    assert "current_user" in hints
    hints_ep = typing.get_type_hints(checklists_mod.get_event_checklists)
    assert "current_user" in hints_ep


def test_checklist_api_crud_and_cross_event_protection(isolated_phase2_client):
    client, _ = isolated_phase2_client
    headers, _ = _register(client, "chk_user", "chk_user@example.com")

    evt1 = client.post("/api/v1/events", json={
        "name": "Checklist Gala 1", "type": "Birthday", "location": "Pune",
        "date": "2030-06-10", "guests": 40, "budget": 60000.0, "currency": "₹",
    }, headers=headers).json()["id"]

    evt2 = client.post("/api/v1/events", json={
        "name": "Checklist Gala 2", "type": "Birthday", "location": "Mumbai",
        "date": "2030-06-20", "guests": 40, "budget": 60000.0, "currency": "₹",
    }, headers=headers).json()["id"]

    create_res = client.post(f"/api/v1/events/{evt1}/checklists", json={
        "task_name": "Confirm caterer tasting",
        "description": "Verify Jain counter setup",
        "priority": "High",
        "deadline": "2 weeks before",
        "status": "Pending",
        "responsible_person": "Event Lead",
        "budget_category": "Catering",
    }, headers=headers)
    assert create_res.status_code == 201
    item_id = create_res.json()["id"]

    list_res = client.get(f"/api/v1/events/{evt1}/checklists", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total_tasks"] == 1

    # Cross-event update/delete mismatch must return 404
    assert client.patch(f"/api/v1/events/{evt2}/checklists/{item_id}", json={"status": "Completed"}, headers=headers).status_code == 404
    assert client.delete(f"/api/v1/events/{evt2}/checklists/{item_id}", headers=headers).status_code == 404

    patch_res = client.patch(f"/api/v1/events/{evt1}/checklists/{item_id}", json={"status": "Completed"}, headers=headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "Completed"

    del_res = client.delete(f"/api/v1/events/{evt1}/checklists/{item_id}", headers=headers)
    assert del_res.status_code == 204


def test_checklist_autosave_payload_schema_compatibility(isolated_phase2_client):
    """Verify the exact autosave checklist payload built by frontend passes FastAPI validation cleanly (201, not 422)."""
    client, _ = isolated_phase2_client
    evt_id = client.post("/api/v1/events", json={
        "name": "Autosave Test Event", "type": "Party", "location": "Goa",
        "date": "2030-09-01", "guests": 50, "budget": 90000.0, "currency": "₹",
    }).json()["id"]

    autosave_payload = {
        "task_name": "4 Weeks Before: Lock venue contract",
        "description": "",
        "priority": "Medium",
        "deadline": "Preparation Phase",
        "status": "Pending",
        "responsible_person": "Event Lead",
        "budget_category": "Preparation",
    }
    res = client.post(f"/api/v1/events/{evt_id}/checklists", json=autosave_payload)
    assert res.status_code == 201
    assert res.json()["task_name"] == autosave_payload["task_name"]


# -----------------------------------------------------------------------------
# 2. Explicit bcrypt Dependency Check
# -----------------------------------------------------------------------------

def test_explicit_bcrypt_in_requirements_and_functional():
    req_text = Path("requirements.txt").read_text(encoding="utf-8")
    assert any(line.strip().lower().startswith("bcrypt==") for line in req_text.splitlines())
    hashed = hash_password("VerifyBcrypt123!")
    assert verify_password("VerifyBcrypt123!", hashed) is True


# -----------------------------------------------------------------------------
# 3. Agent Demo Fallback Transparency
# -----------------------------------------------------------------------------

def test_partial_agent_fallback_never_masked_as_live(monkeypatch):
    """If an individual agent fails in live mode (demo=False), plan source must be partial_fallback, never 'live'."""
    from ai.agents.supervisor import EventSupervisorAgent
    from ai.agents.schemas import (
        SupervisorTaskPlan,
        ThemeAgentOutput,
        VenueAgentOutput,
        CateringAgentOutput,
        BudgetAgentOutput,
        ScheduleAgentOutput,
        AgentPaletteColor,
    )
    import ai.agents.schedule_agent as sched_mod
    import ai.agents.theme_agent as theme_mod
    import ai.agents.venue_agent as venue_mod
    import ai.agents.catering_agent as cat_mod
    import ai.agents.budget_agent as bud_mod
    import ai.agents.supervisor as sup_mod
    import ai.workflow.multi_agent_graph as graph_mod

    monkeypatch.setattr(sched_mod, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(theme_mod, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(venue_mod, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(cat_mod, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(bud_mod, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(sup_mod, "GEMINI_API_KEY", "fake-live-key")

    # Schedule agent fails live Gemini call -> must return source="fallback"
    def failing_llm(*args, **kwargs):
        raise RuntimeError("503 UNAVAILABLE: Service temporarily unavailable")

    monkeypatch.setattr(sched_mod, "get_gemini_llm", failing_llm)

    event_data = {
        "name": "Transparency Gala", "type": "Anniversary", "location": "Pune",
        "date": "2030-10-15", "guests": 60, "budget": 200000.0, "currency": "₹", "demo": False,
    }
    sched_out = sched_mod.run_schedule_agent(event_data)
    assert sched_out.source == "fallback"
    assert sched_out.fallback_reason is not None

    # Simulate live supervisor + live theme/venue/catering + fallback schedule
    sup_plan = SupervisorTaskPlan(
        event_summary="Live summary",
        market_tier="Tier-2",
        assigned_tasks={"theme_agent": "t", "venue_agent": "v", "catering_agent": "c", "budget_agent": "b", "schedule_agent": "s"},
        source="live",
    )
    theme_out = ThemeAgentOutput(
        theme="Live Theme",
        concept=["Live concept"],
        palette=[AgentPaletteColor(name="Gold", hex="#D4AF37", role="Primary")],
        decoration=["Live decor"],
        decor_cost_estimate=36000.0,
        source="live",
    )
    venue_out = VenueAgentOutput(venue_category="Banquet", venue_guidance=["Live venue"], venue_cost_estimate=50000.0, source="live")
    cat_out = CateringAgentOutput(service_style="Buffet", catering=["Live catering"], catering_cost_estimate=70000.0, source="live")
    bud_out = BudgetAgentOutput(
        cost_estimates={"Venue": 50000.0, "Catering": 70000.0, "Decoration": 36000.0, "Entertainment": 20000.0, "Photography": 14000.0, "Logistics": 6000.0, "Contingency": 4000.0},
        total_allocated=200000.0,
        budget_limit=200000.0,
        saving_tips=["Tip 1", "Tip 2", "Tip 3"],
        source="python_authority",
        tips_source="live",
    )

    synthesized = EventSupervisorAgent.synthesize_final_plan(
        event_data=event_data,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=cat_out,
        budget_output=bud_out,
        schedule_output=sched_out,
        supervisor_plan=sup_plan,
    )
    assert synthesized["source"] == "partial_fallback"
    assert "schedule_agent" in synthesized["fallback_agents"]
    assert synthesized["agent_statuses"]["theme_agent"]["source"] == "live"
    assert synthesized["agent_statuses"]["schedule_agent"]["source"] == "fallback"

    # When FastAPI /events/generate returns this plan, it must NOT overwrite source to "live"
    monkeypatch.setattr(graph_mod, "run_multi_agent_workflow", lambda *a, **kw: synthesized)
    import backend.api.v1.endpoints.events as events_ep
    monkeypatch.setattr(events_ep, "GEMINI_API_KEY", "fake-live-key")
    monkeypatch.setattr(events_ep, "run_multi_agent_workflow", lambda *a, **kw: synthesized)

    client = TestClient(app)
    res = client.post("/api/v1/events/generate", json=event_data)
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "partial_fallback"
    assert "schedule_agent" in body["fallback_agents"]


# -----------------------------------------------------------------------------
# 5. Guest & User Event Isolation
# -----------------------------------------------------------------------------

def test_guest_and_authenticated_event_isolation(isolated_phase2_client):
    """Authenticated users must NOT access another user's private events OR unassigned guest events."""
    client, _ = isolated_phase2_client
    headers_a, _ = _register(client, "user_alice", "alice_p2@example.com")
    headers_b, _ = _register(client, "user_bob", "bob_p2@example.com")

    # Guest creates an unassigned event
    guest_evt_id = client.post("/api/v1/events", json={
        "name": "Guest Demo Event", "type": "Birthday", "location": "Delhi",
        "date": "2030-07-01", "guests": 30, "budget": 50000.0, "currency": "₹",
    }).json()["id"]

    # Alice creates a private event
    alice_evt_id = client.post("/api/v1/events", json={
        "name": "Alice Private Event", "type": "Wedding", "location": "Jaipur",
        "date": "2030-08-01", "guests": 100, "budget": 250000.0, "currency": "₹",
    }, headers=headers_a).json()["id"]

    # Alice lists events -> sees ONLY her own event, NOT guest event
    alice_list = client.get("/api/v1/events", headers=headers_a).json()
    alice_ids = [e["id"] for e in alice_list["events"]]
    assert alice_evt_id in alice_ids
    assert guest_evt_id not in alice_ids

    # Alice cannot view, update, delete, or read checklists of unassigned guest event -> 403
    assert client.get(f"/api/v1/events/{guest_evt_id}", headers=headers_a).status_code == 403
    assert client.put(f"/api/v1/events/{guest_evt_id}", json={"name": "Claimed"}, headers=headers_a).status_code == 403
    assert client.delete(f"/api/v1/events/{guest_evt_id}", headers=headers_a).status_code == 403
    assert client.get(f"/api/v1/events/{guest_evt_id}/checklists", headers=headers_a).status_code == 403

    # Bob cannot access Alice's event -> 403
    assert client.get(f"/api/v1/events/{alice_evt_id}", headers=headers_b).status_code == 403

    # Guest lists events -> sees ONLY guest event, NOT Alice's private event
    guest_list = client.get("/api/v1/events").json()
    guest_ids = [e["id"] for e in guest_list["events"]]
    assert guest_evt_id in guest_ids
    assert alice_evt_id not in guest_ids
    assert client.get(f"/api/v1/events/{guest_evt_id}").status_code == 200
    assert client.get(f"/api/v1/events/{alice_evt_id}").status_code == 401


# -----------------------------------------------------------------------------
# 6. Deployment Configuration (Dev vs Production)
# -----------------------------------------------------------------------------

def test_deployment_config_dev_and_prod_modes(monkeypatch):
    dev_settings = Settings(APP_ENV="development", JWT_SECRET="X9#mK2$pQ7!vL4&nR8*wZ1@tB6^yH3%jD5")
    assert dev_settings.is_production is False
    assert dev_settings.docs_enabled is True
    assert "http://localhost:8501" in dev_settings.cors_origins

    prod_settings = Settings(
        APP_ENV="production",
        JWT_SECRET="X9#mK2$pQ7!vL4&nR8*wZ1@tB6^yH3%jD5",
        ALLOWED_ORIGINS="https://app.example.com, https://api.example.com/",
        ENABLE_API_DOCS=None,
    )
    assert prod_settings.is_production is True
    assert prod_settings.docs_enabled is False
    assert prod_settings.cors_origins == ["https://app.example.com", "https://api.example.com"]


# -----------------------------------------------------------------------------
# 7. SQLite WAL Mode & Concurrent Writes Reliability
# -----------------------------------------------------------------------------

def test_sqlite_wal_mode_and_concurrent_writes():
    temp_dir = tempfile.mkdtemp(prefix="wal_test_")
    try:
        db_file = Path(temp_dir) / "wal_test.db"
        eng = create_engine(
            f"sqlite:///{db_file.as_posix()}",
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        sa_event.listen(eng, "connect", set_sqlite_pragma)
        Base.metadata.create_all(bind=eng)
        LocalSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)

        with eng.connect() as conn:
            mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
            busy = conn.execute(text("PRAGMA busy_timeout")).scalar()
            assert str(mode).lower() == "wal"
            assert fk == 1
            assert busy >= 5000

        # Concurrent multi-threaded writes must succeed cleanly without database lock errors
        errors = []

        def worker(idx: int):
            try:
                with LocalSession() as db:
                    crud.create_event(db, {
                        "name": f"Concurrent Event {idx}",
                        "type": "Party",
                        "location": "Pune",
                        "date": "2030-10-10",
                        "guests": 50,
                        "budget": 50000.0,
                        "currency": "₹",
                    })
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Concurrent SQLite writes failed: {errors}"
        with LocalSession() as db:
            assert crud.count_events(db, user_id=None) == 6
        eng.dispose()
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# -----------------------------------------------------------------------------
# 8. Rate Limiting Tests
# -----------------------------------------------------------------------------

def test_rate_limiting_returns_429_when_exceeded(isolated_phase2_client, monkeypatch):
    client, _ = isolated_phase2_client
    rate_limiter.reset()
    monkeypatch.setenv("ENABLE_RATE_LIMIT_TESTS", "1")
    monkeypatch.setattr(app_settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(app_settings, "RATE_LIMIT_RESET_MAX", 2)
    monkeypatch.setattr(app_settings, "RATE_LIMIT_WINDOW_SECONDS", 60)

    r1 = client.post("/api/v1/auth/forgot-password", json={"email": "rl1@example.com"})
    r2 = client.post("/api/v1/auth/forgot-password", json={"email": "rl2@example.com"})
    r3 = client.post("/api/v1/auth/forgot-password", json={"email": "rl3@example.com"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers
    assert "Rate limit exceeded" in r3.json()["detail"]
    rate_limiter.reset()
