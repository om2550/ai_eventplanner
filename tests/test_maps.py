"""Mocked coverage for Google Maps config and responses; no live API requests."""
import httpx
import pytest

import utils.maps as maps


class FakeResponse:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code

    def json(self):
        return self._data


def test_coordinates_validate_range_and_numeric_types():
    assert maps.validate_coordinates("18.52", "73.85") == (18.52, 73.85)
    for pair in [(91, 0), (0, 181), (float("nan"), 0), (True, 0), (None, 1)]:
        with pytest.raises(ValueError):
            maps.validate_coordinates(*pair)


def test_missing_maps_key_is_helpful(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "")
    with pytest.raises(maps.MapsError, match="GOOGLE_MAPS_API_KEY"):
        maps.search_places("event venues near Pune")


def test_places_request_parses_only_returned_fields(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-only-key")
    calls = []
    payload = {"places": [{
        "id": "place-1", "displayName": {"text": "Example Hall"},
        "formattedAddress": "Pune", "location": {"latitude": 18.5, "longitude": 73.8},
        "rating": 4.4, "userRatingCount": 21,
        "currentOpeningHours": {"openNow": True},
    }]}
    monkeypatch.setattr(maps.httpx, "request", lambda method, url, **kwargs: (calls.append((method, url, kwargs)) or FakeResponse(payload)))
    places = maps.search_places("banquet halls near Pune", center=(18.5, 73.8))
    assert places[0]["name"] == "Example Hall"
    assert places[0]["rating"] == 4.4
    assert places[0]["open_now"] is True
    assert places[0]["maps_url"].startswith("https://www.google.com/maps/search/")
    assert "X-Goog-FieldMask" in calls[0][2]["headers"]
    assert calls[0][2]["json"]["locationBias"]["circle"]["radius"] == 5000.0


def test_places_empty_and_malformed_results(monkeypatch):
    assert maps.parse_places_response({"places": []}) == []
    with pytest.raises(ValueError):
        maps.parse_places_response({"places": "wrong"})
    places = maps.parse_places_response({"places": [{"displayName": {"text": "No coordinates"}, "location": {"latitude": 100, "longitude": 500}}]})
    assert places[0]["location"] is None
    assert places[0]["rating"] is None


def test_google_api_auth_error_does_not_leak_response_or_key(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "secret-test-value")
    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse({"error": {"message": "secret-test-value"}}, 403))
    with pytest.raises(maps.MapsError) as error:
        maps.search_places("venues near Pune")
    assert "secret-test-value" not in str(error.value)


def test_network_timeout_is_actionable(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-only-key")
    def timeout(*args, **kwargs):
        request = httpx.Request("POST", maps.PLACES_SEARCH_URL)
        raise httpx.TimeoutException("timed out", request=request)
    monkeypatch.setattr(maps.httpx, "request", timeout)
    with pytest.raises(maps.MapsError, match="timeout"):
        maps.search_places("venues near Pune")


def test_geocode_parses_response_and_handles_empty(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-only-key")
    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse({"results": [{"location": {"latitude": 18.52, "longitude": 73.85}, "formattedAddress": "Pune, India"}]}))
    assert maps.geocode_address("Pune") == {"latitude": 18.52, "longitude": 73.85, "address": "Pune, India", "place_id": None}
    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse({"results": []}))
    with pytest.raises(maps.MapsError, match="could not find"):
        maps.geocode_address("unknown place")


def test_routes_use_returned_distance_and_time(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-only-key")
    calls = []
    monkeypatch.setattr(maps.httpx, "request", lambda method, url, **kwargs: (calls.append(kwargs) or FakeResponse({"routes": [{"distanceMeters": 4250, "duration": "735s"}]})))
    result = maps.compute_route({"latitude": 18.5, "longitude": 73.8}, {"latitude": 18.6, "longitude": 73.9}, "WALK")
    assert result == {"distance_meters": 4250.0, "duration_seconds": 735.0, "travel_mode": "WALK"}
    assert calls[0]["headers"]["X-Goog-FieldMask"] == "routes.distanceMeters,routes.duration"


def test_route_no_result_and_invalid_mode(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_API_KEY", "test-only-key")
    monkeypatch.setattr(maps.httpx, "request", lambda *args, **kwargs: FakeResponse({"routes": []}))
    with pytest.raises(maps.MapsError, match="no route"):
        maps.compute_route({"latitude": 0, "longitude": 0}, {"latitude": 1, "longitude": 1})
    with pytest.raises(ValueError, match="travel mode"):
        maps.compute_route({"latitude": 0, "longitude": 0}, {"latitude": 1, "longitude": 1}, "FLY")


def test_maps_embed_needs_distinct_browser_key_and_directions_are_keyless(monkeypatch):
    monkeypatch.setattr(maps, "GOOGLE_MAPS_BROWSER_KEY", "browser-only-key")
    url = maps.maps_embed_url(place_id="place-1")
    assert "browser-only-key" in url
    assert maps.maps_embed_url(query="Pune") is not None
    assert maps.directions_url("Pune", place_id="place-1").startswith("https://www.google.com/maps/dir/?")
    monkeypatch.setattr(maps, "GOOGLE_MAPS_BROWSER_KEY", "")
    assert maps.maps_embed_url(query="Pune") is None
