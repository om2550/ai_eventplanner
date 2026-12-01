"""Pydantic schemas for Google Maps integration."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class PlacesSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Text query or place category")
    center_lat: Optional[float] = None
    center_lng: Optional[float] = None
    limit: int = Field(default=8, ge=1, le=20)


class PlaceItem(BaseModel):
    id: str
    name: str
    address: str
    location: Optional[Dict[str, float]] = None
    rating: Optional[float] = None
    user_rating_count: Optional[int] = None
    maps_url: str
    open_now: Optional[bool] = None
    price_level: Optional[str] = None
    business_status: Optional[str] = None
    primary_type: Optional[str] = None


class GeocodeRequest(BaseModel):
    address: str = Field(..., min_length=1)


class GeocodeResponse(BaseModel):
    latitude: float
    longitude: float
    address: str
    place_id: Optional[str] = None


class RouteComputeRequest(BaseModel):
    origin: Dict[str, Any] = Field(..., description="Origin coordinates with latitude & longitude")
    destination: Dict[str, Any] = Field(..., description="Destination coordinates with latitude & longitude")
    travel_mode: str = Field(default="DRIVE", description="DRIVE, WALK, BICYCLE, TRANSIT")


class RouteResponse(BaseModel):
    distance_meters: float
    duration_seconds: float
    travel_mode: str
