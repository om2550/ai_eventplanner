"""A consent-based, minimal browser geolocation Streamlit component."""
from pathlib import Path
import streamlit.components.v1 as components

_FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "location_component"
_browser_location = components.declare_component("ai_event_planner_browser_location", path=str(_FRONTEND))


def browser_location(key: str = "browser_location"):
    """Render an opt-in button; no browser location is requested during page load."""
    return _browser_location(key=key, default=None)
