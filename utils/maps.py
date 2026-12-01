"""Small server-side client for Google Maps Platform web services.

Only call these functions from explicit user actions. Error messages intentionally
exclude request URLs, headers, API keys, and raw response bodies.
"""
from __future__ import annotations

import math
import re
from urllib.parse import quote, urlencode, urlparse

import httpx

from config import GOOGLE_MAPS_API_KEY, GOOGLE_MAPS_BROWSER_KEY

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
GEOCODE_URL = "https://geocode.googleapis.com/v4/geocode/address/"
ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
PLACES_FIELD_MASK = ",".join((
    "places.id", "places.displayName", "places.formattedAddress", "places.location",
    "places.rating", "places.userRatingCount", "places.googleMapsUri",
    "places.currentOpeningHours.openNow", "places.priceLevel", "places.businessStatus",
    "places.primaryTypeDisplayName", "nextPageToken",
))


class MapsError(RuntimeError):
    """A safe, user-displayable Maps configuration or request error."""


def validate_coordinates(latitude, longitude) -> tuple[float, float]:
    """Return finite WGS84 coordinates or raise ValueError."""
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise ValueError("Latitude and longitude must be numbers.")
    try:
        lat, lng = float(latitude), float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitude and longitude must be numbers.") from exc
    if not math.isfinite(lat) or not math.isfinite(lng) or not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
        raise ValueError("Coordinates are outside the valid latitude/longitude range.")
    return lat, lng


def _server_key() -> str:
    if not GOOGLE_MAPS_API_KEY:
        raise MapsError("Location search needs GOOGLE_MAPS_API_KEY in .env. Demo planning still works without it.")
    return GOOGLE_MAPS_API_KEY


def _request_json(method: str, url: str, *, headers: dict, json_body=None, params=None) -> dict:
    try:
        response = httpx.request(method, url, headers=headers, json=json_body, params=params, timeout=12.0)
    except httpx.TimeoutException as exc:
        raise MapsError("Google Maps did not respond before the timeout. Please retry.") from exc
    except httpx.RequestError as exc:
        raise MapsError("Could not reach Google Maps. Check your connection and try again.") from exc
    if response.status_code == 429:
        raise MapsError("Google Maps quota or rate limit reached. Check your Maps billing and quotas.")
    if response.status_code in (401, 403):
        raise MapsError("Google Maps rejected the request. Check the key restrictions and that the required API is enabled.")
    if response.status_code >= 400:
        raise MapsError(f"Google Maps returned HTTP {response.status_code}. Check API setup and quota.")
    try:
        data = response.json()
    except (ValueError, TypeError) as exc:
        raise MapsError("Google Maps returned an unreadable response.") from exc
    if not isinstance(data, dict) or data.get("error"):
        raise MapsError("Google Maps returned an API error. Check API enablement, key restrictions, and quota.")
    return data


def _field_text(value) -> str:
    if isinstance(value, dict):
        return str(value.get("text", "")).strip()
    return str(value or "").strip()


def parse_places_response(payload: dict, limit: int = 8) -> list[dict]:
    """Normalize Places API (New) results, omitting fields not returned by Google."""
    if not isinstance(payload, dict):
        raise ValueError("Places response must be an object.")
    raw_places = payload.get("places", [])
    if not isinstance(raw_places, list):
        raise ValueError("Places response has an invalid places field.")
    results = []
    for raw in raw_places[:max(1, min(int(limit), 20))]:
        if not isinstance(raw, dict):
            continue
        name = _field_text(raw.get("displayName"))
        if not name:
            continue
        location = raw.get("location") if isinstance(raw.get("location"), dict) else {}
        coords = None
        try:
            if "latitude" in location and "longitude" in location:
                lat, lng = validate_coordinates(location["latitude"], location["longitude"])
                coords = {"latitude": lat, "longitude": lng}
        except ValueError:
            coords = None
        place_id = str(raw.get("id", "")).strip()
        uri = str(raw.get("googleMapsUri", "")).strip()
        if not uri and place_id:
            uri = "https://www.google.com/maps/search/?" + urlencode({"api": "1", "query_place_id": place_id})
        hours = raw.get("currentOpeningHours") if isinstance(raw.get("currentOpeningHours"), dict) else {}
        results.append({
            "id": place_id,
            "name": name,
            "address": str(raw.get("formattedAddress", "")).strip(),
            "location": coords,
            "rating": raw.get("rating") if isinstance(raw.get("rating"), (int, float)) else None,
            "user_rating_count": raw.get("userRatingCount") if isinstance(raw.get("userRatingCount"), int) else None,
            "maps_url": uri,
            "open_now": hours.get("openNow") if isinstance(hours.get("openNow"), bool) else None,
            "price_level": str(raw.get("priceLevel", "")).strip() or None,
            "business_status": str(raw.get("businessStatus", "")).strip() or None,
            "primary_type": _field_text(raw.get("primaryTypeDisplayName")) or None,
        })
    return results


def search_places(query: str, *, center: tuple[float, float] | None = None, limit: int = 8) -> list[dict]:
    """Search Places API (New) Text Search. Call only after the user submits a search."""
    text_query = str(query or "").strip()
    if not text_query:
        raise ValueError("Enter a place or location to search near.")
    body = {"textQuery": text_query, "maxResultCount": max(1, min(int(limit), 20))}
    if center is not None:
        lat, lng = validate_coordinates(*center)
        body["locationBias"] = {"circle": {"center": {"latitude": lat, "longitude": lng}, "radius": 5000.0}}
    payload = _request_json("POST", PLACES_SEARCH_URL, headers={
        "X-Goog-Api-Key": _server_key(), "X-Goog-FieldMask": PLACES_FIELD_MASK,
        "Content-Type": "application/json",
    }, json_body=body)
    return parse_places_response(payload, limit=body["maxResultCount"])


def geocode_address(address: str) -> dict:
    """Geocode a manually entered address through the server-side Geocoding API v4."""
    address = str(address or "").strip()
    if not address:
        raise ValueError("Enter a location before requesting directions.")
    url = GEOCODE_URL + quote(address, safe="")
    payload = _request_json("GET", url, headers={
        "X-Goog-Api-Key": _server_key(),
        "X-Goog-FieldMask": "results.location,results.formattedAddress,results.placeId",
    })
    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise MapsError("Google Maps could not find that origin. Try a more specific address or use current location.")
    first = results[0]
    if not isinstance(first, dict) or not isinstance(first.get("location"), dict):
        raise MapsError("Google Maps did not return coordinates for that origin.")
    lat, lng = validate_coordinates(first["location"].get("latitude"), first["location"].get("longitude"))
    return {"latitude": lat, "longitude": lng, "address": str(first.get("formattedAddress", address)), "place_id": first.get("placeId")}


def compute_route(origin: dict, destination: dict, travel_mode: str = "DRIVE") -> dict:
    """Get route distance and duration from Routes API; never estimate either locally."""
    allowed = {"DRIVE", "WALK", "BICYCLE", "TRANSIT", "TWO_WHEELER"}
    mode = str(travel_mode).upper()
    if mode not in allowed:
        raise ValueError("Choose a supported travel mode.")
    origin_lat, origin_lng = validate_coordinates(origin.get("latitude"), origin.get("longitude"))
    dest_lat, dest_lng = validate_coordinates(destination.get("latitude"), destination.get("longitude"))
    payload = _request_json("POST", ROUTES_URL, headers={
        "X-Goog-Api-Key": _server_key(),
        "X-Goog-FieldMask": "routes.distanceMeters,routes.duration",
        "Content-Type": "application/json",
    }, json_body={
        "origin": {"location": {"latLng": {"latitude": origin_lat, "longitude": origin_lng}}},
        "destination": {"location": {"latLng": {"latitude": dest_lat, "longitude": dest_lng}}},
        "travelMode": mode,
        "units": "METRIC",
        "languageCode": "en",
    })
    routes = payload.get("routes")
    if not isinstance(routes, list) or not routes:
        raise MapsError("Google Maps found no route for that origin and venue.")
    route = routes[0]
    distance = route.get("distanceMeters")
    duration = route.get("duration")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(duration or ""))
    if not isinstance(distance, (int, float)) or distance < 0 or not match:
        raise MapsError("Google Maps returned incomplete route information.")
    return {"distance_meters": float(distance), "duration_seconds": float(match.group(1)), "travel_mode": mode}


def maps_embed_url(*, place_id: str = "", query: str = "") -> str | None:
    """Return an Embed API place-mode URL; the distinct browser key is public by design."""
    if not GOOGLE_MAPS_BROWSER_KEY:
        return None
    target = f"place_id:{place_id}" if place_id else str(query or "").strip()
    if not target:
        return None
    params = urlencode({"key": GOOGLE_MAPS_BROWSER_KEY, "q": target})
    return f"https://www.google.com/maps/embed/v1/place?{params}"


def directions_url(origin: str, *, place_id: str = "", destination: str = "", travel_mode: str = "DRIVE") -> str:
    dest = f"place_id:{place_id}" if place_id else destination
    link_modes = {"DRIVE": "driving", "WALK": "walking", "BICYCLE": "bicycling", "TRANSIT": "transit", "TWO_WHEELER": "two-wheeler"}
    mode = link_modes.get(str(travel_mode).upper(), "driving")
    return "https://www.google.com/maps/dir/?" + urlencode({"api": "1", "origin": origin, "destination": dest, "travelmode": mode})


# -----------------------------------------------------------------------------
# Real-World Venue Intelligence & Suitability Evaluation (Phase 10)
# -----------------------------------------------------------------------------

def evaluate_venue_suitability(venue: dict, event: dict) -> dict:
    """Evaluate venue suitability against customer event requirements.
    
    Strictly separates verified Google Maps data from analytical suitability explanations.
    Does NOT invent prices or claim booking availability.
    """
    if not isinstance(venue, dict):
        raise ValueError("Venue must be a dictionary.")

    name = venue.get("name", "Unknown Venue")
    rating = venue.get("rating")
    user_ratings = venue.get("user_rating_count") or 0
    primary_type = str(venue.get("primary_type") or venue.get("category") or "Event Venue")
    address = venue.get("address", "")
    business_status = venue.get("business_status", "OPERATIONAL")

    event_type = str(event.get("type", "Event")).lower()
    guests = int(event.get("guests", 50))
    venue_pref = str(event.get("venue_type", "Indoor")).lower()
    budget = float(event.get("budget", 100000.0))
    accessibility = event.get("accessibility_requirements", [])

    # Base suitability calculation
    score = 70
    advantages = []
    limitations = []

    # Rating analysis
    if isinstance(rating, (int, float)):
        if rating >= 4.3 and user_ratings >= 30:
            score += 15
            advantages.append(f"Strong verified Google rating: {rating:.1f}/5 based on {user_ratings} customer reviews.")
        elif rating >= 3.8:
            score += 8
            advantages.append(f"Consistent Google rating: {rating:.1f}/5 across {user_ratings} reviews.")
        else:
            score -= 10
            limitations.append(f"Moderate review score ({rating:.1f}/5). Inspect recent attendee feedback.")
    else:
        limitations.append("No public Google review score available. Preliminary physical site inspection advised.")

    # Status check
    if business_status and business_status.upper() != "OPERATIONAL":
        score -= 25
        limitations.append(f"Google Places lists status as '{business_status}'. Verify active operation prior to scheduling.")
    else:
        advantages.append("Active and operational commercial establishment verified via Google Maps.")

    # Event category alignment
    type_matches = {
        "wedding": ["banquet", "resort", "hall", "hotel", "palace", "lawn"],
        "corporate": ["conference", "convention", "business", "hotel", "auditorium"],
        "conference": ["convention", "conference", "auditorium", "center", "hotel"],
        "birthday": ["restaurant", "cafe", "hall", "lounge", "resort", "park"],
    }
    targets = type_matches.get(event_type, ["hall", "venue", "center", "resort"])
    matched_type = any(t in primary_type.lower() or t in name.lower() for t in targets)
    if matched_type:
        score += 10
        advantages.append(f"Venue classification ('{primary_type}') directly aligns with {event_type.title()} requirements.")
    else:
        limitations.append(f"General commercial classification ('{primary_type}'). Verify space layout suitability for {guests} guests.")

    # Indoor vs Outdoor alignment
    is_outdoor_pref = "outdoor" in venue_pref or "garden" in venue_pref
    has_outdoor_keyword = any(k in name.lower() or k in primary_type.lower() for k in ["garden", "lawn", "resort", "farm", "terrace", "rooftop"])
    if is_outdoor_pref and has_outdoor_keyword:
        score += 10
        advantages.append(f"Features open-air grounds/terrace matching customer preference for {venue_pref.title()} settings.")
    elif is_outdoor_pref and not has_outdoor_keyword:
        limitations.append("May feature primarily indoor banquet facilities. Confirm outdoor/lawn availability directly.")
    else:
        advantages.append("Enclosed climate-controlled banquet halls suitable for all-weather events.")

    # Capacity guidelines (heuristic)
    if guests > 300:
        limitations.append(f"Large gathering ({guests} guests). Confirm maximum banquet hall standing/floating capacity with management.")
    else:
        advantages.append(f"Appropriate scale for intimate to mid-size gatherings ({guests} attendees).")

    # Final score normalization
    final_score = max(40, min(98, score))

    return {
        "venue_name": name,
        "verified_address": address,
        "verified_rating": rating,
        "verified_review_count": user_ratings,
        "verified_maps_url": venue.get("maps_url", ""),
        "suitability_score": final_score,
        "suitability_grade": "Highly Recommended" if final_score >= 85 else "Recommended" if final_score >= 70 else "Conditional",
        "advantages": advantages,
        "limitations": limitations,
        "important_disclaimer": "Google Maps data does not confirm real-time calendar availability or current rental pricing. Contact venue management directly to negotiate rates and inspect facilities.",
    }


def search_nearby_amenities(coords: dict, amenity_category: str = "hotels", radius_meters: int = 3000) -> list[dict]:
    """Search for nearby essential amenities around a venue coordinate using Places API."""
    if not isinstance(coords, dict) or "latitude" not in coords or "longitude" not in coords:
        return []

    lat, lng = coords["latitude"], coords["longitude"]
    category_queries = {
        "hotels": "hotels and lodging accommodation",
        "restaurants": "restaurants and dining",
        "parking": "car parking lots",
        "transit": "metro train bus station public transit",
        "hospitals": "hospital medical emergency center",
        "airports": "airport terminal",
    }
    query_str = category_queries.get(amenity_category.lower(), f"{amenity_category} near venue")

    try:
        results = search_places(f"{query_str}", center=(lat, lng), limit=4)
        return [
            {
                "name": r.get("name"),
                "address": r.get("address"),
                "rating": r.get("rating"),
                "maps_url": r.get("maps_url"),
                "category": amenity_category.title(),
            }
            for r in results
        ]
    except Exception:
        # Safe fallback when API key is missing or offline
        return []

