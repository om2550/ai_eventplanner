"""Automated independent tests for FastAPI backend endpoints."""
from fastapi.testclient import TestClient
import pytest
from backend.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "Welcome to AI Event Planner API" in data["message"]
    assert data["docs"] == "/docs"


def test_health_check_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app"] == "AI Event Planner API"


def test_validate_event_success():
    payload = {
        "name": "Aditi's 25th Birthday",
        "location": "Pune",
        "date": "2030-05-15",
        "guests": 50,
        "budget": 100000.0,
        "currency": "₹",
    }
    response = client.post("/api/events/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert len(data["errors"]) == 0


def test_validate_event_errors():
    payload = {
        "name": "",
        "location": "",
        "date": "not-a-date",
        "guests": 0,
        "budget": -500,
        "currency": "",
    }
    response = client.post("/api/events/validate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is False
    assert len(data["errors"]) >= 4


def test_events_generate_demo_mode():
    payload = {
        "name": "Kavita's Anniversary",
        "type": "Anniversary",
        "location": "Mumbai",
        "date": "2030-07-25",
        "guests": 60,
        "budget": 150000.0,
        "currency": "₹",
        "theme": "Silver Elegance",
        "demo": True,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "demo"
    assert len(data["overview"]) >= 1
    assert data["theme"] == "Silver Elegance"
    assert len(data["palette"]) >= 1
    assert data["palette"][0]["hex"].startswith("#")
    assert isinstance(data["cost_estimates"], dict)
    assert len(data["checklist"]) >= 1


def test_events_generate_missing_gemini_key(monkeypatch):
    import backend.api.v1.endpoints.events as events_module
    monkeypatch.setattr(events_module, "GEMINI_API_KEY", "")

    payload = {
        "name": "Tech Conference",
        "type": "Corporate event",
        "location": "Hyderabad",
        "date": "2030-09-10",
        "guests": 100,
        "budget": 500000.0,
        "currency": "₹",
        "demo": False,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 400
    assert "Gemini API key is not configured" in response.json()["detail"]


def test_events_generate_live_mocked(monkeypatch):
    import backend.api.v1.endpoints.events as events_module
    import agents.event_planner as planner
    monkeypatch.setattr(events_module, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(planner, "GEMINI_API_KEY", "test-key")

    mock_plan = {
        "overview": ["A great tech conference in Hyderabad."],
        "theme": "Innovation & Future",
        "concept": ["Modern tech keynote with breakout sessions."],
        "palette": [{"name": "Tech Blue", "hex": "#1E3A8A"}, {"name": "Slate", "hex": "#64748B"}],
        "decoration": ["LED screens and branded banners"],
        "venue_guidance": ["Ensure high-speed internet and AV equipment."],
        "catering": ["Buffet lunch with coffee breaks."],
        "entertainment": ["Panel discussion and quiz."],
        "schedule": ["9:00 AM — Registration", "5:00 PM — Networking"],
        "checklist": ["Book auditorium", "Confirm keynote speakers"],
        "invitation": "Join us for Innovation & Future in Hyderabad!",
        "cost_estimates": {"Venue": 200000.0, "Catering": 150000.0, "AV": 150000.0},
        "saving_tips": ["Book venue early"],
    }
    monkeypatch.setattr(events_module, "generate_plan", lambda event: mock_plan)

    payload = {
        "name": "Tech Conference",
        "type": "Corporate event",
        "location": "Hyderabad",
        "date": "2030-09-10",
        "guests": 100,
        "budget": 500000.0,
        "currency": "₹",
        "demo": False,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "live"
    assert data["theme"] == "Innovation & Future"
    assert len(data["palette"]) == 2


def test_get_saved_events():
    response = client.get("/api/events")
    assert response.status_code == 200
    data = response.json()
    assert "events" in data
    assert "total" in data


def test_budget_calculate_endpoint():
    payload = {
        "total_budget": 100000.0,
        "allocations": {"Venue": 20.0, "Food": 40.0, "Other": 40.0},
    }
    response = client.post("/api/budget/calculate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["total_budget"] == 100000.0
    assert data["estimated_total"] == 100000.0
    assert data["remaining"] == 0.0
    assert data["over_budget"] is False
    assert data["categories"]["Venue"] == 20000.0


def test_budget_calculate_invalid_budget():
    payload = {"total_budget": -500}
    response = client.post("/api/budget/calculate", json=payload)
    assert response.status_code == 422


def test_budget_summarize_endpoint():
    payload = {
        "total_budget": 50000.0,
        "estimates": {"Venue": 35000.0, "Food": 25000.0},
    }
    response = client.post("/api/budget/summarize", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["estimated_total"] == 60000.0
    assert data["remaining"] == -10000.0
    assert data["over_budget"] is True


def test_pdf_generate_endpoint():
    payload = {
        "event": {
            "name": "Graduation Party",
            "type": "College event",
            "location": "Pune",
            "date": "2030-06-15",
            "guests": 80,
            "budget": 120000.0,
            "currency": "₹",
        },
        "plan": {
            "overview": ["Celebrate hard work and graduation!"],
            "theme": "Gold & Black",
            "concept": ["Formal photo corner"],
            "palette": [{"name": "Gold", "hex": "#D4AF37"}],
            "decoration": ["Streamers"],
            "venue_guidance": ["Outdoor lawn"],
            "catering": ["Finger food"],
            "entertainment": ["DJ setup"],
            "schedule": ["6 PM — Start"],
            "checklist": ["Hire DJ"],
            "invitation": "Come celebrate graduation!",
            "saving_tips": ["DIY photobooth"],
        },
        "budget": {
            "categories": {"Venue": 50000.0, "Food": 70000.0},
            "estimated_total": 120000.0,
            "remaining": 0.0,
        },
    }
    response = client.post("/api/pdf/generate", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_maps_places_endpoint(monkeypatch):
    import utils.maps as maps
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-key")

    class FakeResponse:
        status_code = 200
        def json(self):
            return {"places": [{
                "id": "place-xyz",
                "displayName": {"text": "Sunset Banquet Hall"},
                "formattedAddress": "FC Road, Pune",
                "location": {"latitude": 18.52, "longitude": 73.85},
                "rating": 4.5,
                "userRatingCount": 85,
                "currentOpeningHours": {"openNow": True},
            }]}

    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse())

    payload = {"query": "banquet halls near Pune", "limit": 4}
    response = client.post("/api/maps/places", json=payload)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 1
    assert results[0]["name"] == "Sunset Banquet Hall"
    assert results[0]["rating"] == 4.5


def test_maps_route_endpoint(monkeypatch):
    import utils.maps as maps
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-key")

    class FakeResponse:
        status_code = 200
        def json(self):
            return {"routes": [{"distanceMeters": 4800, "duration": "720s"}]}

    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse())

    payload = {
        "origin": {"latitude": 18.52, "longitude": 73.85},
        "destination": {"latitude": 18.55, "longitude": 73.88},
        "travel_mode": "DRIVE",
    }
    response = client.post("/api/maps/route", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["distance_meters"] == 4800.0
    assert data["duration_seconds"] == 720.0
