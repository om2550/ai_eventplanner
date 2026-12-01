"""Comprehensive tests for SQLite database, SQLAlchemy models, CRUD operations, and API endpoints."""
import os
import tempfile
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from database.session import Base, get_db, set_sqlite_pragma
from database.models import EventModel, EventPlanModel, BudgetAllocationModel
from database import crud
from backend.main import app


# -----------------------------------------------------------------------------
# Test Database Fixtures (Isolated Temporary SQLite File)
# -----------------------------------------------------------------------------

@pytest.fixture(scope="function")
def test_db_session():
    """Create a temporary isolated SQLite database file for each test."""
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_isolated.db")
    test_db_url = f"sqlite:///{db_path}"

    test_engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    db = TestingSessionLocal()
    # Enable SQLite foreign keys explicitly on test connection
    db.execute(text("PRAGMA foreign_keys=ON"))
    try:
        yield db
    finally:
        db.close()
        test_engine.dispose()
        try:
            os.remove(db_path)
            os.rmdir(temp_dir)
        except OSError:
            pass


@pytest.fixture(scope="function")
def client_with_test_db(test_db_session):
    """FastAPI TestClient with overridden get_db dependency pointing to the test database."""
    def override_get_db():
        try:
            yield test_db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


# -----------------------------------------------------------------------------
# Unit Tests: Models & CRUD
# -----------------------------------------------------------------------------

def test_database_connection_and_tables(test_db_session):
    """Verify tables exist and can be queried."""
    result = test_db_session.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
    table_names = [row[0] for row in result]
    assert "events" in table_names
    assert "event_plans" in table_names
    assert "budget_records" in table_names


def test_create_and_retrieve_event(test_db_session):
    """Verify event creation and retrieval by ID and listing."""
    event_data = {
        "name": "Ananya's Sangeet",
        "type": "Wedding",
        "location": "Udaipur",
        "date": "2030-11-20",
        "guests": 200,
        "budget": 1500000.0,
        "currency": "₹",
        "theme": "Royal Palace",
    }
    event = crud.create_event(test_db_session, event_data)
    assert event.id is not None
    assert event.name == "Ananya's Sangeet"
    assert event.budget == 1500000.0

    retrieved = crud.get_event(test_db_session, event.id)
    assert retrieved is not None
    assert retrieved.name == event.name
    assert retrieved.location == "Udaipur"

    all_events = crud.get_events(test_db_session)
    assert len(all_events) == 1
    assert crud.count_events(test_db_session) == 1


def test_update_and_delete_event(test_db_session):
    """Verify event updating and deletion."""
    event = crud.create_event(test_db_session, {
        "name": "Corporate Summit",
        "type": "Corporate event",
        "location": "Bengaluru",
        "date": "2030-10-15",
        "guests": 150,
        "budget": 800000.0,
        "currency": "₹",
    })

    # Update event
    updated = crud.update_event(test_db_session, event.id, {"budget": 950000.0, "guests": 180})
    assert updated.budget == 950000.0
    assert updated.guests == 180

    # Delete event
    assert crud.delete_event(test_db_session, event.id) is True
    assert crud.get_event(test_db_session, event.id) is None
    assert crud.delete_event(test_db_session, "non-existent-id") is False


def test_event_plan_crud_and_cascade_delete(test_db_session):
    """Verify plan persistence, retrieval, and cascade deletion when event is deleted."""
    event = crud.create_event(test_db_session, {
        "name": "Birthday Gala",
        "type": "Birthday",
        "location": "Goa",
        "date": "2030-12-05",
        "guests": 50,
        "budget": 200000.0,
        "currency": "₹",
    })

    plan_data = {
        "theme": "Boho Sunset",
        "overview": ["A relaxed beach celebration"],
        "concept": ["Lanterns and live music"],
        "palette": [{"name": "Coral", "hex": "#FF6F61"}],
        "decoration": ["Rattan lanterns"],
        "venue_guidance": ["Private beach resort"],
        "catering": ["Seafood feast"],
        "entertainment": ["Sunset DJ"],
        "schedule": ["5:00 PM — Welcome"],
        "checklist": ["Book DJ", "Order cake"],
        "invitation": "Join us by the sea!",
        "cost_estimates": {"Venue": 80000.0, "Catering": 70000.0},
        "saving_tips": ["Book weekday"],
        "source": "live",
    }

    plan = crud.create_plan(test_db_session, event.id, plan_data)
    assert plan.id is not None
    assert plan.event_id == event.id
    assert plan.theme == "Boho Sunset"
    assert plan.palette == [{"name": "Coral", "hex": "#FF6F61"}]

    # Retrieve plan
    plans = crud.get_plans_by_event(test_db_session, event.id)
    assert len(plans) == 1
    assert plans[0].id == plan.id

    # Update plan (e.g. edited invitation)
    updated_plan = crud.update_plan(test_db_session, plan.id, {"invitation": "Updated: Join us at 4 PM!"})
    assert updated_plan.invitation == "Updated: Join us at 4 PM!"

    # Verify Cascade Delete: deleting event must delete associated plan
    crud.delete_event(test_db_session, event.id)
    assert crud.get_plan(test_db_session, plan.id) is None


def test_budget_record_crud_and_cascade_delete(test_db_session):
    """Verify budget record persistence and cascade deletion."""
    event = crud.create_event(test_db_session, {
        "name": "Anniversary Dinner",
        "type": "Anniversary",
        "location": "Delhi",
        "date": "2030-08-14",
        "guests": 30,
        "budget": 100000.0,
        "currency": "₹",
    })

    budget_data = {
        "total_budget": 100000.0,
        "estimated_total": 95000.0,
        "remaining": 5000.0,
        "utilization_percent": 95.0,
        "over_budget": False,
        "categories": {"Venue": 40000.0, "Food": 45000.0, "Decor": 10000.0},
    }

    budget_record = crud.create_budget_record(test_db_session, event.id, budget_data)
    assert budget_record.id is not None
    assert budget_record.event_id == event.id
    assert budget_record.remaining == 5000.0

    records = crud.get_budgets_by_event(test_db_session, event.id)
    assert len(records) == 1
    assert records[0].id == budget_record.id

    # Verify Cascade Delete
    crud.delete_event(test_db_session, event.id)
    assert crud.get_budget_record(test_db_session, budget_record.id) is None


def test_foreign_key_constraint_prevents_orphan_plan(test_db_session):
    """Verify that saving a plan with an invalid event_id is rejected."""
    plan_data = {
        "theme": "Orphan Plan",
        "overview": ["Test"],
        "palette": [],
    }
    with pytest.raises(ValueError, match="not found"):
        crud.create_plan(test_db_session, "non-existent-event-id", plan_data)


def test_transaction_rollback_on_error(test_db_session):
    """Verify that database transaction is safely rolled back on error."""
    # Attempting to insert an event with missing required field
    with pytest.raises(Exception):
        crud.create_event(test_db_session, {"name": None})  # name nullable=False

    # Ensure transaction wasn't left in a broken state
    assert crud.count_events(test_db_session) == 0


# -----------------------------------------------------------------------------
# Integration Tests: FastAPI Database Endpoints
# -----------------------------------------------------------------------------

def test_api_create_and_list_events(client_with_test_db):
    """Test POST /api/events and GET /api/events."""
    payload = {
        "name": "Rohan's Farewell",
        "type": "Farewell",
        "location": "Chennai",
        "date": "2030-04-10",
        "guests": 40,
        "budget": 60000.0,
        "currency": "₹",
        "theme": "Memory Lane",
    }
    res = client_with_test_db.post("/api/events", json=payload)
    assert res.status_code == 201
    created = res.json()
    assert created["id"] is not None
    assert created["name"] == "Rohan's Farewell"

    # List events
    list_res = client_with_test_db.get("/api/events")
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 1
    assert len(data["events"]) == 1
    assert data["events"][0]["id"] == created["id"]


def test_api_get_event_by_id_and_not_found(client_with_test_db):
    """Test GET /api/events/{id} and 404 response."""
    # 404 on non-existent
    res = client_with_test_db.get("/api/events/does-not-exist")
    assert res.status_code == 404

    # Create then retrieve
    create_res = client_with_test_db.post("/api/events", json={
        "name": "Festival Celebration",
        "type": "Festival",
        "location": "Kolkata",
        "date": "2030-10-01",
        "guests": 300,
        "budget": 400000.0,
        "currency": "₹",
    })
    event_id = create_res.json()["id"]

    get_res = client_with_test_db.get(f"/api/events/{event_id}")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Festival Celebration"
    assert "plans" in get_res.json()
    assert "budgets" in get_res.json()


def test_api_update_and_delete_event(client_with_test_db):
    """Test PUT /api/events/{id} and DELETE /api/events/{id}."""
    create_res = client_with_test_db.post("/api/events", json={
        "name": "Initial Name",
        "type": "Birthday",
        "location": "Nagpur",
        "date": "2030-03-01",
        "guests": 25,
        "budget": 30000.0,
        "currency": "₹",
    })
    event_id = create_res.json()["id"]

    # Update
    update_res = client_with_test_db.put(f"/api/events/{event_id}", json={"name": "Updated Name", "budget": 45000.0})
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Updated Name"
    assert update_res.json()["budget"] == 45000.0

    # Delete
    del_res = client_with_test_db.delete(f"/api/events/{event_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    # Confirm deleted
    assert client_with_test_db.get(f"/api/events/{event_id}").status_code == 404


def test_api_save_and_retrieve_event_plans(client_with_test_db):
    """Test POST /api/events/{id}/plans, GET /api/events/{id}/plans, GET /api/plans/{id}, PUT /api/plans/{id}."""
    reg_res = client_with_test_db.post("/api/v1/auth/register", json={
        "full_name": "Plan Owner",
        "email": "plan_owner@example.com",
        "username": "plan_owner",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "terms_accepted": True,
    })
    assert reg_res.status_code == 201
    auth_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

    event_res = client_with_test_db.post("/api/events", json={
        "name": "Wedding Reception",
        "type": "Wedding",
        "location": "Jaipur",
        "date": "2030-12-12",
        "guests": 250,
        "budget": 2000000.0,
        "currency": "₹",
    }, headers=auth_headers)
    event_id = event_res.json()["id"]

    plan_payload = {
        "overview": ["A royal reception in Jaipur"],
        "theme": "Regal Rajput",
        "concept": ["Folk dance and royal dining"],
        "palette": [{"name": "Royal Red", "hex": "#9B111E"}],
        "decoration": ["Marigold curtains"],
        "venue_guidance": ["Heritage haveli"],
        "catering": ["Rajasthani thali"],
        "entertainment": ["Folk musicians"],
        "schedule": ["7:00 PM — Royal welcome"],
        "checklist": ["Book haveli"],
        "invitation": "Please grace the royal reception!",
        "cost_estimates": {"Venue": 800000.0, "Food": 700000.0},
        "saving_tips": ["Package discount"],
        "source": "live",
    }

    # Save plan to event
    plan_res = client_with_test_db.post(f"/api/events/{event_id}/plans", json=plan_payload, headers=auth_headers)
    assert plan_res.status_code == 201
    plan_id = plan_res.json()["id"]
    assert plan_res.json()["theme"] == "Regal Rajput"

    # Retrieve plans for event
    list_plans_res = client_with_test_db.get(f"/api/events/{event_id}/plans", headers=auth_headers)
    assert list_plans_res.status_code == 200
    assert len(list_plans_res.json()) == 1

    # Retrieve specific plan by ID
    get_plan_res = client_with_test_db.get(f"/api/plans/{plan_id}", headers=auth_headers)
    assert get_plan_res.status_code == 200
    assert get_plan_res.json()["id"] == plan_id

    # Update editable fields of plan
    update_plan_res = client_with_test_db.put(f"/api/plans/{plan_id}", json={
        "invitation": "Updated invitation: Royal reception at 6:30 PM!"
    }, headers=auth_headers)
    assert update_plan_res.status_code == 200
    assert "6:30 PM" in update_plan_res.json()["invitation"]


def test_api_save_and_retrieve_budget_records(client_with_test_db):
    """Test POST /api/events/{id}/budget and GET /api/events/{id}/budget."""
    event_res = client_with_test_db.post("/api/events", json={
        "name": "College Fest",
        "type": "College event",
        "location": "Pune",
        "date": "2030-02-15",
        "guests": 500,
        "budget": 300000.0,
        "currency": "₹",
    })
    event_id = event_res.json()["id"]

    budget_payload = {
        "total_budget": 300000.0,
        "estimated_total": 300000.0,
        "remaining": 0.0,
        "utilization_percent": 100.0,
        "over_budget": False,
        "categories": {"Stage": 100000.0, "Sound": 80000.0, "Prizes": 120000.0},
    }

    create_budget_res = client_with_test_db.post(f"/api/events/{event_id}/budget", json=budget_payload)
    assert create_budget_res.status_code == 201
    assert create_budget_res.json()["total_budget"] == 300000.0

    get_budgets_res = client_with_test_db.get(f"/api/events/{event_id}/budget")
    assert get_budgets_res.status_code == 200
    assert len(get_budgets_res.json()) == 1
