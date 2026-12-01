"""Pydantic schemas for event inputs, validation, and persistence."""
from typing import Optional, Dict, Any, List
from datetime import date, datetime
from pydantic import BaseModel, Field, field_validator, ConfigDict

from backend.schemas.plan import EventPlanInDB
from backend.schemas.budget import BudgetRecordInDB


class EventBase(BaseModel):
    name: str = Field(..., min_length=1, description="Event name")
    type: str = Field(default="Birthday", description="Event type")
    location: str = Field(..., min_length=1, description="Event location or preferred venue area")
    date: str = Field(..., description="ISO event date YYYY-MM-DD")
    guests: int = Field(default=50, ge=1, le=100000, description="Number of guests")
    budget: float = Field(..., gt=0, description="Total event budget")
    currency: str = Field(default="₹", description="Budget currency symbol")
    theme: Optional[str] = Field(default="", description="Theme preference")
    palette_preference: Optional[str] = Field(default="", description="Color palette preference")
    color_preference: Optional[str] = Field(default="", description="Alias for color palette preference")
    venue_type: Optional[str] = Field(default="Indoor", description="Indoor, Outdoor, or Both")
    cuisine: Optional[str] = Field(default="", description="Cuisine preferences")
    dietary: Optional[str] = Field(default="", description="Dietary requirements")
    decoration_preferences: Optional[str] = Field(default="", description="Decoration preferences")
    entertainment_preferences: Optional[str] = Field(default="", description="Entertainment preferences")
    additional_instructions: Optional[str] = Field(default="", description="Special instructions")
    selected_venue: Optional[Dict[str, Any]] = Field(default=None, description="User-selected venue candidate")
    demo: Optional[bool] = Field(default=False, description="Whether to generate a deterministic demo plan")

    # Advanced specifications (Phase 10)
    duration_hours: Optional[float] = Field(default=4.0, ge=0.5, le=168.0, description="Duration in hours")
    budget_tier: Optional[str] = Field(default="balanced", description="economical, balanced, or premium")
    accessibility_requirements: Optional[List[str]] = Field(default_factory=list, description="Accessibility requirements")
    category_data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Event-type specific attributes")
    budget_priorities: Optional[Dict[str, int]] = Field(default_factory=dict, description="Priority weightings 1-5")

    @field_validator("date")
    @classmethod
    def validate_iso_date(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
        except (ValueError, TypeError):
            raise ValueError("Choose a valid event date in YYYY-MM-DD format.")
        return v

    def to_event_dict(self) -> Dict[str, Any]:
        """Convert to internal dictionary format expected by agents and generators."""
        data = self.model_dump()
        pref = data.get("palette_preference") or data.get("color_preference") or ""
        data["palette_preference"] = pref
        data["color_preference"] = pref
        return data


class EventCreate(EventBase):
    pass


class EventUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    location: Optional[str] = None
    date: Optional[str] = None
    guests: Optional[int] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    theme: Optional[str] = None
    palette_preference: Optional[str] = None
    venue_type: Optional[str] = None
    cuisine: Optional[str] = None
    dietary: Optional[str] = None
    decoration_preferences: Optional[str] = None
    entertainment_preferences: Optional[str] = None
    additional_instructions: Optional[str] = None
    selected_venue: Optional[Dict[str, Any]] = None

    @field_validator("date")
    @classmethod
    def validate_optional_iso_date(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            try:
                date.fromisoformat(v)
            except (ValueError, TypeError):
                raise ValueError("Choose a valid event date in YYYY-MM-DD format.")
        return v


class EventInDB(EventBase):
    id: str
    user_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EventWithDetails(EventInDB):
    plans: List[EventPlanInDB] = Field(default_factory=list)
    budgets: List[BudgetRecordInDB] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class EventListResponse(BaseModel):
    events: List[EventInDB]
    total: int


class EventValidationRequest(BaseModel):
    name: Optional[str] = ""
    location: Optional[str] = ""
    date: Optional[Any] = None
    guests: Optional[Any] = None
    budget: Optional[Any] = None
    currency: Optional[str] = ""


class EventValidationResponse(BaseModel):
    valid: bool
    errors: List[str] = []
