from pathlib import Path
from streamlit.testing.v1 import AppTest

PROJECT = Path(__file__).resolve().parents[1]


def test_generate_demo_button_renders_and_keeps_plan():
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    assert not app.exception
    app.text_input(key="event_name").set_value("Test birthday")
    app.text_input(key="event_location").set_value("Pune")
    app.button[1].click().run()
    assert not app.exception
    plan = app.session_state["event_plan"]
    assert plan["source"] == "demo"
    assert plan["overview"]
    assert any("Sample plan" in element.value for element in app.caption)
    app.run()
    assert app.session_state["event_plan"]["overview"]
    metrics = [element.value for element in app.metric]
    assert "₹100,000" in metrics
    assert "₹0" in metrics
    assert any(element.label == "📄 Download event plan PDF" for element in app.get("download_button"))


def test_places_button_shows_missing_key_and_keeps_demo_app_alive(monkeypatch):
    import config, utils.maps
    from frontend.api_client import api_client
    monkeypatch.setattr(config, "GOOGLE_MAPS_API_KEY", "")
    monkeypatch.setattr(utils.maps, "GOOGLE_MAPS_API_KEY", "")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")
    monkeypatch.setattr(api_client, "base_url", "http://127.0.0.1:9999")
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    app.text_input(key="event_location").set_value("Pune")
    app.button[2].click().run()
    assert not app.exception
    assert any("GOOGLE_MAPS_API_KEY" in item.value for item in app.info)
    assert any("GOOGLE_MAPS_API_KEY" in item.value for item in app.error)

def test_browser_location_value_is_validated_and_applied_only_when_returned():
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    app.session_state["browser_location"] = {"status": "ok", "latitude": 18.52, "longitude": 73.85, "timestamp": 456}
    app.run()
    assert not app.exception
    assert app.session_state["event_location"] == "18.520000, 73.850000"
    assert app.session_state["geo_coords"] == {"latitude": 18.52, "longitude": 73.85}


def test_denied_browser_location_does_not_break_manual_entry():
    app = AppTest.from_file(str(PROJECT / "main.py"), default_timeout=25).run()
    app.session_state["browser_location"] = {"status": "error", "message": "Location permission was denied.", "timestamp": 457}
    app.run()
    assert not app.exception
    assert app.session_state["event_location"] == ""
    assert "denied" in app.session_state["geo_notice"].lower()
