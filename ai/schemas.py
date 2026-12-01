"""Pydantic schemas for LangChain structured outputs."""
import re
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, field_validator


class PaletteColorSchema(BaseModel):
    name: str = Field(..., description="Descriptive name of the color, e.g. 'Sage Green'")
    hex: str = Field(..., description="Hexadecimal color code in '#RRGGBB' format, e.g. '#7A9E7E'")

    @field_validator("hex")
    @classmethod
    def validate_hex(cls, v: str) -> str:
        code = v.strip() if isinstance(v, str) else ""
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", code):
            raise ValueError(f"Invalid HEX color code '{code}'. Must be in format #RRGGBB.")
        return code.upper()


class EventPlanSchema(BaseModel):
    overview: List[str] = Field(
        ...,
        min_length=1,
        description="6 to 10 detailed strings covering event concept, objectives, guest demographics, atmosphere, recommended format, practical considerations, and constraints."
    )
    theme: str = Field(
        ...,
        min_length=1,
        description="Creative cohesive theme title."
    )
    concept: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 detailed points on creative styling narrative, color psychology, lighting mood, entrance drama, stage backdrop, and guest experience."
    )
    palette: List[PaletteColorSchema] = Field(
        ...,
        min_length=1,
        description="3 to 5 cohesive colors with valid HEX codes."
    )
    decoration: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 detailed decoration recommendations covering Entrance, Stage, Photo booth, Dining, Table centerpieces, Lighting, and Florals. Each zone must include concept, materials, quantity, estimated cost, setup, and lower-cost alternative."
    )
    venue_guidance: List[str] = Field(
        ...,
        min_length=1,
        description="6 to 10 points covering venue category, space/sq ft requirements, seating capacity, power/DG backup, acoustics, accessibility, parking, weather backup, and selection checklist."
    )
    catering: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 points detailing welcome drinks, starters, mains, sides, desserts, live counters, vegetarian, vegan, Jain, gluten-free, allergen management, portions, and per-person rates."
    )
    entertainment: List[str] = Field(
        ...,
        min_length=1,
        description="6 to 10 points detailing entertainment formats, emcee/host direction, music/DJ, performances, interactive activities, child-friendly options, tech requirements, and costs."
    )
    schedule: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 15 chronological milestones with time, activity, duration, lead coordinator, and dependencies."
    )
    checklist: List[str] = Field(
        ...,
        min_length=1,
        description="12 to 20 actionable checklist items grouped across 4 weeks before, 1 week before, 1 day before, event day, and after event."
    )
    invitation: str = Field(
        ...,
        min_length=1,
        description="Full invitation text containing both a formal invitation draft and a concise WhatsApp invite with RSVP, dress code, and arrival details."
    )
    cost_estimates: Dict[str, float] = Field(
        ...,
        description="Suggested non-negative cost breakdown by category (Venue, Catering, Decoration, Entertainment, Photography, Invitations, Logistics, Contingency) in event currency."
    )
    saving_tips: List[str] = Field(
        ...,
        min_length=1,
        description="5 to 8 practical, actionable money-saving strategies."
    )

    @field_validator("cost_estimates")
    @classmethod
    def validate_costs(cls, v: Dict[str, Any]) -> Dict[str, float]:
        if not isinstance(v, dict) or not v:
            raise ValueError("cost_estimates must be a non-empty dictionary.")
        clean = {}
        for cat, val in v.items():
            if not isinstance(cat, str) or not cat.strip():
                continue
            try:
                num = float(val)
                if num < 0:
                    raise ValueError(f"Cost estimate for '{cat}' cannot be negative.")
                clean[cat.strip()] = round(num, 2)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid cost value for category '{cat}': {val}") from exc
        return clean
