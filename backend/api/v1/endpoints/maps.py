"""Google Maps integration endpoints wrapping existing utils.maps."""
from typing import List
from fastapi import APIRouter, HTTPException
from backend.schemas.maps import (
    PlacesSearchRequest, PlaceItem,
    GeocodeRequest, GeocodeResponse,
    RouteComputeRequest, RouteResponse
)
from utils.maps import search_places, geocode_address, compute_route, MapsError, evaluate_venue_suitability, search_nearby_amenities
from pydantic import BaseModel
from typing import Dict, Any, Optional

class VenueSuitabilityRequest(BaseModel):
    venue: Dict[str, Any]
    event: Dict[str, Any]

class NearbyAmenitiesRequest(BaseModel):
    coordinates: Dict[str, float]
    amenity_category: str = "hotels"
    radius_meters: int = 3000

router = APIRouter()


@router.post("/maps/suitability", summary="Evaluate venue suitability against customer event requirements")
def venue_suitability_endpoint(payload: VenueSuitabilityRequest):
    try:
        return evaluate_venue_suitability(payload.venue, payload.event)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/maps/nearby-amenities", summary="Search nearby amenities (hotels, transit, hospitals) around venue")
def nearby_amenities_endpoint(payload: NearbyAmenitiesRequest):
    try:
        return search_nearby_amenities(payload.coordinates, payload.amenity_category, payload.radius_meters)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/maps/places", response_model=List[PlaceItem], summary="Search nearby places via Google Places API (New)")
def search_places_endpoint(payload: PlacesSearchRequest):
    center = None
    if payload.center_lat is not None and payload.center_lng is not None:
        center = (payload.center_lat, payload.center_lng)
    try:
        results = search_places(payload.query, center=center, limit=payload.limit)
        return [PlaceItem(**item) for item in results]
    except (MapsError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/maps/geocode", response_model=GeocodeResponse, summary="Geocode address to coordinates")
def geocode_endpoint(payload: GeocodeRequest):
    try:
        result = geocode_address(payload.address)
        return GeocodeResponse(**result)
    except (MapsError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/maps/route", response_model=RouteResponse, summary="Compute route distance and duration")
def compute_route_endpoint(payload: RouteComputeRequest):
    try:
        result = compute_route(payload.origin, payload.destination, payload.travel_mode)
        return RouteResponse(**result)
    except (MapsError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
