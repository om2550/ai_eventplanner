"""Pydantic schemas for event plans."""
import re
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict


class PaletteColor(BaseModel):
    name: str = Field(..., min_length=1)
    hex: str = Field(..., description="HEX color code, e.g. #7A9E7E")

    @field_validator("hex")
    @classmethod
    def validate_hex(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            raise ValueError(f"Invalid HEX color code: {v}")
        return v


class EventPlanBase(BaseModel):
    overview: List[str] = Field(default_factory=list)
    theme: str = Field(default="")
    concept: List[str] = Field(default_factory=list)
    palette: List[PaletteColor] = Field(default_factory=list)
    decoration: List[str] = Field(default_factory=list)
    venue_guidance: List[str] = Field(default_factory=list)
    catering: List[str] = Field(default_factory=list)
    entertainment: List[str] = Field(default_factory=list)
    schedule: List[str] = Field(default_factory=list)
    checklist: List[str] = Field(default_factory=list)
    invitation: str = Field(default="")
    cost_estimates: Dict[str, float] = Field(default_factory=dict)
    saving_tips: List[str] = Field(default_factory=list)
    source: str = Field(default="live")
    rag_sources: List[str] = Field(default_factory=list)
    grounded_with_rag: bool = Field(default=False)
    retrieved_chunks: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    detailed_schedule: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    detailed_catering: Optional[Dict[str, Any]] = Field(default_factory=dict)
    detailed_decoration: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    scenarios: Optional[Dict[str, Any]] = Field(default_factory=dict)
    raw_plan_data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    agent_outputs: Optional[Dict[str, Any]] = Field(default_factory=dict)
    agent_statuses: Optional[Dict[str, Any]] = Field(default_factory=dict)
    fallback_agents: List[str] = Field(default_factory=list)
    workflow_status: Optional[str] = Field(default="completed")
    revision_info: Optional[Dict[str, Any]] = Field(default_factory=dict)


class EventPlanResponse(EventPlanBase):
    pass


class EventPlanCreate(EventPlanBase):
    pass


class EventPlanUpdate(BaseModel):
    invitation: Optional[str] = None
    checklist: Optional[List[str]] = None
    theme: Optional[str] = None
    overview: Optional[List[str]] = None
    decoration: Optional[List[str]] = None
    catering: Optional[List[str]] = None
    entertainment: Optional[List[str]] = None
    schedule: Optional[List[str]] = None
    saving_tips: Optional[List[str]] = None
    cost_estimates: Optional[Dict[str, float]] = None


class EventPlanInDB(EventPlanBase):
    id: str
    event_id: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
