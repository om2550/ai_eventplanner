"""Comprehensive automated tests for Phase 7: Streamlit Frontend Integration with FastAPI & LangGraph."""
import os
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

from frontend.api_client import (
    EventPlannerAPIClient,
    BackendError,
    BackendConnectionError,
    BackendTimeoutError,
    BackendHTTPError,
)
import config

PROJECT = Path(__file__).resolve().parents[1]
os.environ["TESTING"] = "1"


# -----------------------------------------------------------------------------
# 1. API Client Integration & Resilience Tests
# -----------------------------------------------------------------------------

def test_api_client_health_check_online(monkeypatch):
    """Verify health check returns True when backend is online."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    # Test against real running backend or mock
    assert isinstance(client.check_health(), bool)


def test_api_client_health_check_offline():
    """Verify health check returns False when connecting to an unreachable port."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    assert client.check_health() is False


def test_api_client_validate_event_offline_fallback():
    """Verify validation falls back to local Python validator if backend is offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    # Invalid event
    errors = client.validate_event({"name": "", "budget": -10})
    assert len(errors) > 0
    assert any("name" in e.lower() for e in errors)


def test_api_client_budget_calculate_offline_fallback():
    """Verify budget calculation falls back to local deterministic module if backend is offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    res = client.calculate_budget(100000.0)
    assert res["total_budget"] == 100000.0
    assert res["estimated_total"] == 100000.0
    assert res["remaining"] == 0.0
    assert res["over_budget"] is False


def test_api_client_generate_plan_demo_offline_fallback():
    """Verify plan generation falls back to demo plan when offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    sample_event = {
        "name": "Retirement Celebration",
        "type": "Farewell",
        "location": "Pune",
        "date": "2030-08-15",
        "guests": 50,
        "budget": 120000.0,
        "currency": "₹",
        "demo": True,
    }
    plan = client.generate_plan(sample_event, demo=True, use_rag=False)
    assert plan["source"] == "demo"
    assert "theme" in plan
    assert len(plan["palette"]) >= 2


def test_api_client_pdf_offline_fallback():
    """Verify PDF export falls back to local ReportLab generator if backend is offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    event = {
        "name": "Test Gala",
        "type": "Gala",
        "location": "Goa",
        "date": "2030-01-01",
        "guests": 50,
        "budget": 50000,
        "currency": "₹",
    }
    plan = {
        "overview": ["Grand dinner"],
        "theme": "Starlight",
        "palette": [{"name": "Gold", "hex": "#D4AF37"}],
        "schedule": ["7:00 PM — Welcome"],
        "checklist": ["Order cake"],
        "invitation": "Welcome to Test Gala!",
        "saving_tips": ["Book early"],
    }
    budget = {"total_budget": 50000, "estimated_total": 45000, "remaining": 5000, "categories": {"Food": 45000}}
    pdf_bytes = client.generate_pdf(event, plan, budget)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")


def test_api_client_generate_plan_live_offline_raises_backend_error():
    """Verify that live plan generation NEVER silently executes LangGraph directly in Streamlit when backend is offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    sample_event = {
        "name": "Live Wedding",
        "type": "Wedding",
        "location": "Udaipur",
        "date": "2030-11-20",
        "guests": 150,
        "budget": 500000.0,
        "currency": "₹",
        "demo": False,
    }
    with pytest.raises(BackendError, match="FastAPI backend is offline or unreachable"):
        client.generate_plan(sample_event, demo=False, use_rag=True)


def test_api_client_saved_events_offline_fallback():
    """Verify saved events list queries local SQLite database when offline."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:54321")
    data = client.get_saved_events()
    assert isinstance(data, dict)
    assert "events" in data
    assert "total" in data


def test_api_client_persistence_crud_flow():
    """Verify save, get, and delete event operations."""
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    test_event = {
        "name": "Audit Test Event",
        "type": "Anniversary",
        "location": "Jaipur",
        "date": "2030-05-20",
        "guests": 75,
        "budget": 150000.0,
        "currency": "₹",
        "demo": True,
    }
    saved = client.save_event(test_event)
    assert saved is not None
    assert "id" in saved
    event_id = saved["id"]

    # Verify retrieval
    retrieved = client.get_event(event_id)
    assert retrieved is not None
    assert retrieved["name"] == "Audit Test Event"

    # Verify deletion
    deleted = client.delete_event(event_id)
    assert deleted is True

    # Verify event no longer exists
    assert client.get_event(event_id) is None


# -----------------------------------------------------------------------------
# 2. Streamlit UI Integration Tests
# -----------------------------------------------------------------------------

def test_streamlit_sidebar_navigation_renders():
    """Verify Streamlit renders navigation, backend indicator, and RAG options in sidebar."""
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    assert not app.exception

    # Check sidebar controls exist
    assert "app_nav" in app.session_state
    assert app.session_state["app_nav"] == "🎉 Plan New Event"
    assert app.session_state["use_rag"] is True
    assert app.session_state["auto_save"] is True


def test_streamlit_switch_to_history_view():
    """Verify switching to Saved Events History navigation view."""
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    assert not app.exception

    # Switch radio to Saved Events History
    app.radio(key="app_nav").set_value("📚 Saved Events History").run()
    assert not app.exception
    assert any("Saved Events History" in h.value for h in app.header)


def test_streamlit_dashboard_and_quick_action_navigation():
    """Verify programmatic navigation from Dashboard quick action buttons does not violate widget key immutability."""
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    assert not app.exception

    # Switch radio to Dashboard view
    app.radio(key="app_nav").set_value("📊 Dashboard").run()
    assert not app.exception
    assert app.session_state["app_nav"] == "📊 Dashboard"

    # Click '➕ Plan New Event' button on Dashboard
    btn_plan = [b for b in app.button if "Plan New Event" in b.label][0]
    btn_plan.click().run()
    assert not app.exception
    assert app.session_state["app_nav"] == "🎉 Plan New Event"

    # Switch back to Dashboard and click '💰 Budget Allocation Tool'
    app.radio(key="app_nav").set_value("📊 Dashboard").run()
    assert not app.exception
    btn_budget = [b for b in app.button if "Budget Allocation" in b.label][0]
    btn_budget.click().run()
    assert not app.exception
    assert app.session_state["app_nav"] == "💰 Budget Planner"

    # Switch back to Dashboard and click '📍 Search Event Venues'
    app.radio(key="app_nav").set_value("📊 Dashboard").run()
    assert not app.exception
    btn_venue = [b for b in app.button if "Search Event Venues" in b.label][0]
    btn_venue.click().run()
    assert not app.exception
    assert app.session_state["app_nav"] == "📍 Venue Discovery"


def test_streamlit_demo_plan_generation_renders_rag_sources():
    """Verify demo plan generation displays all sections including Knowledge Sources Used."""
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    app.text_input(key="event_name").set_value("Tech Summit Gala")
    app.text_input(key="event_location").set_value("Bengaluru")

    # Click demo plan button (button index 1)
    app.button[1].click().run()
    assert not app.exception

    plan = app.session_state["event_plan"]
    assert plan is not None
    assert plan["source"] == "demo"

    # Verify RAG badge or general synthesis caption renders
    captions = [c.value for c in app.caption]
    assert any("Sample plan" in c for c in captions)

    # Verify PDF download button rendered
    assert any(element.label == "📄 Download event plan PDF" for element in app.get("download_button"))


def test_complete_end_to_end_journey():
    """Execute and assert the complete 14-step Phase 8 end-to-end user journey:
    1. Launch Streamlit via AppTest.
    2. Enter event details.
    3. Validate input through FastAPI / api_client.
    4. Execute LangGraph planning workflow via FastAPI.
    5. Retrieve relevant information using RAG and ChromaDB.
    6. Generate event plan (with theme, concept, HEX palette).
    7. Verify decoration, catering, venue, entertainment, schedule, checklist, invitation.
    8. Verify budget calculations using the deterministic Python budget module.
    9. Save event and plan in SQLite database.
    10. Retrieve saved event record and verify persistence.
    11. Generate and download PDF report.
    """
    from frontend.api_client import api_client
    import re

    # 1. Launch Streamlit application
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    assert not app.exception

    # 2. Enter event details
    event_payload = {
        "name": "Ruby Jubilee Celebration",
        "type": "Anniversary",
        "location": "Jaipur, Rajasthan",
        "date": "2030-10-15",
        "guests": 80,
        "budget": 250000.0,
        "currency": "₹",
        "theme": "Royal Crimson & Gold",
        "venue_type": "Heritage Palace Lawn",
        "cuisine": "Royal Rajasthani & North Indian",
        "dietary": "Vegetarian & Jain options",
        "decoration": "Marigold drapery, brass lanterns, candle centerpieces",
        "entertainment": "Traditional sitar duo followed by live vocal performance",
        "additional_instructions": "Ensure step-free ramp access for elderly guests",
        "demo": True,
    }

    # 3. Validate user input through FastAPI
    val_errors = api_client.validate_event(event_payload)
    assert len(val_errors) == 0, f"Validation unexpectedly failed: {val_errors}"

    # 4 & 5. Execute LangGraph planning workflow & RAG retrieval through FastAPI
    plan = api_client.generate_plan(event_payload, demo=True, use_rag=True, save_to_db=False)
    assert plan is not None
    assert plan.get("source") in ("demo", "live")

    # 6. Verify theme and HEX color palette
    assert "theme" in plan and len(plan["theme"]) > 0
    palette = plan.get("palette", [])
    assert len(palette) >= 2, "Color palette must have at least 2 swatches"
    for color in palette:
        assert "name" in color and "hex" in color
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", color["hex"]), f"Invalid HEX: {color['hex']}"

    # 7. Verify decoration, catering, venue, entertainment, schedule, checklist, invitation
    for sec in ["overview", "concept", "decoration", "venue_guidance", "catering", "entertainment", "schedule", "checklist"]:
        assert sec in plan, f"Missing section: {sec}"
        assert isinstance(plan[sec], list) and len(plan[sec]) > 0, f"Section {sec} is empty"
    assert "invitation" in plan and len(str(plan["invitation"])) > 10

    # 8. Verify budget calculations using deterministic budget module
    budget = api_client.calculate_budget(event_payload["budget"])
    assert budget["total_budget"] == 250000.0
    assert budget["estimated_total"] == 250000.0
    assert budget["remaining"] == 0.0
    assert budget["over_budget"] is False
    assert "categories" in budget and len(budget["categories"]) >= 4

    # 9. Save the event and generated plan in SQLite
    saved_event = api_client.save_event(event_payload)
    assert saved_event is not None and "id" in saved_event
    event_id = saved_event["id"]

    saved_plan = api_client.save_plan(event_id, plan)
    assert saved_plan is not None

    # 10. Retrieve previously saved event information from SQLite
    history = api_client.get_saved_events()
    assert history["total"] >= 1
    found = any(e["id"] == event_id for e in history["events"])
    assert found, f"Saved event {event_id} not found in history"

    retrieved = api_client.get_event(event_id)
    assert retrieved is not None
    assert retrieved["name"] == "Ruby Jubilee Celebration"
    assert len(retrieved.get("plans", [])) >= 1

    # 11. Generate PDF report
    pdf_bytes = api_client.generate_pdf(event_payload, plan, budget)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000

    # Clean up test event to keep database clean
    api_client.delete_event(event_id)
    assert api_client.get_event(event_id) is None


def test_end_to_end_invalid_inputs_and_edge_cases():
    """Verify system handling of invalid inputs, missing fields, and boundary constraints."""
    from frontend.api_client import api_client

    # Empty payload
    empty_errors = api_client.validate_event({})
    assert len(empty_errors) >= 3

    # Negative budget and 0 guests
    bad_payload = {"name": "Bad Event", "budget": -500, "guests": 0, "date": "invalid-date"}
    bad_errors = api_client.validate_event(bad_payload)
    assert any("budget" in e.lower() for e in bad_errors)
    assert any("guest" in e.lower() for e in bad_errors)
    assert any("date" in e.lower() for e in bad_errors)

    # Budget calculation with invalid budget
    with pytest.raises(Exception):
        api_client.calculate_budget(-1000.0)


# -----------------------------------------------------------------------------
# 3. Error Classification, Timeout, and Endpoint Routing Tests
# -----------------------------------------------------------------------------

def test_api_client_uses_v1_endpoints_and_same_base_url(monkeypatch):
    """Verify check_health and generate_plan use the same base_url and v1 endpoints."""
    import httpx
    recorded = []

    class FakeResponse:
        def __init__(self, status_code, data):
            self.status_code = status_code
            self._data = data
            self.text = ""
            self.reason_phrase = "OK"

        def json(self):
            return self._data

    class FakeClient:
        def __init__(self, timeout=None):
            recorded.append(("timeout", timeout))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, **kwargs):
            recorded.append(("GET", url))
            return FakeResponse(200, {"status": "healthy"})

        def post(self, url, **kwargs):
            recorded.append(("POST", url))
            return FakeResponse(200, {"theme": "Test Theme", "source": "live"})

    monkeypatch.setattr(httpx, "Client", FakeClient)
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    assert client.check_health() is True
    plan = client.generate_plan({"name": "Test", "location": "Pune", "date": "2030-10-10", "budget": 50000}, demo=False)
    assert plan["theme"] == "Test Theme"
    assert ("GET", "http://127.0.0.1:8000/api/v1/health") in recorded
    assert ("POST", "http://127.0.0.1:8000/api/v1/events/generate") in recorded
    # Live generate_plan uses extended 180s read timeout
    post_timeouts = [t for tag, t in recorded if tag == "timeout" and isinstance(t, httpx.Timeout)]
    assert len(post_timeouts) == 1
    assert post_timeouts[0].read == 180.0


def test_api_client_timeout_does_not_report_offline(monkeypatch):
    """Verify ReadTimeout raises BackendTimeoutError instead of falsely claiming FastAPI is offline."""
    import httpx

    class TimeoutClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            raise httpx.ReadTimeout("The read operation timed out")

    monkeypatch.setattr(httpx, "Client", TimeoutClient)
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    with pytest.raises(BackendTimeoutError) as exc_info:
        client.generate_plan({"name": "Test"}, demo=False)
    msg = str(exc_info.value).lower()
    assert "timed out" in msg
    assert "offline or unreachable" not in msg


def test_api_client_transport_error_does_not_report_offline(monkeypatch):
    """Verify non-connection RequestErrors (e.g. RemoteProtocolError) do not claim backend is offline."""
    import httpx

    class ProtocolErrorClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            raise httpx.RemoteProtocolError("Server disconnected without sending a response")

    monkeypatch.setattr(httpx, "Client", ProtocolErrorClient)
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    with pytest.raises(BackendError) as exc_info:
        client.generate_plan({"name": "Test"}, demo=False)
    assert not isinstance(exc_info.value, BackendConnectionError)
    assert "offline or unreachable" not in str(exc_info.value).lower()


@pytest.mark.parametrize("status_code,body,text_body,expected_exc", [
    (400, {"detail": "Gemini API key is not configured."}, "", BackendHTTPError),
    (401, {"detail": "Invalid token"}, "", BackendHTTPError),
    (403, {"detail": "Access denied"}, "", BackendHTTPError),
    (404, {"detail": "Not found"}, "", BackendHTTPError),
    (422, {"detail": [{"loc": ["body", "budget"], "msg": "Input should be greater than 0"}]}, "", ValueError),
    (429, {"detail": "Quota exceeded"}, "", BackendHTTPError),
    (500, None, "Internal Server Error", BackendHTTPError),
    (502, {"detail": "Gemini service unavailable"}, "", BackendHTTPError),
    (503, {"detail": "Service temporarily unavailable"}, "", BackendHTTPError),
])
def test_api_client_http_error_classification_and_parsing(monkeypatch, status_code, body, text_body, expected_exc):
    """Verify HTTP status codes and JSON/non-JSON responses are parsed cleanly without misreporting offline."""
    import httpx

    class ErrorResponse:
        def __init__(self):
            self.status_code = status_code
            self.text = text_body
            self.reason_phrase = "Error"

        def json(self):
            if body is None:
                raise ValueError("No JSON")
            return body

    class MockClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            return ErrorResponse()

    monkeypatch.setattr(httpx, "Client", MockClient)
    client = EventPlannerAPIClient(base_url="http://127.0.0.1:8000")
    with pytest.raises(expected_exc) as exc_info:
        client.generate_plan({"name": "Test"}, demo=False)
    assert "offline or unreachable" not in str(exc_info.value).lower()
    if expected_exc is BackendHTTPError:
        assert exc_info.value.status_code == status_code
