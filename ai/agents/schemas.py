"""Pydantic schemas for multi-agent event planning system."""
import re
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, field_validator


# -----------------------------------------------------------------------------
# Color Palette Schema
# -----------------------------------------------------------------------------

class AgentPaletteColor(BaseModel):
    name: str = Field(..., description="Descriptive name of the color, e.g. 'Royal Emerald'")
    hex: str = Field(..., description="Hexadecimal color code in '#RRGGBB' format")
    role: str = Field(default="Primary", description="Role of the color (e.g. Dominant, Secondary, Accent, Neutral, Highlight)")

    @field_validator("hex")
    @classmethod
    def validate_hex(cls, v: str) -> str:
        code = v.strip() if isinstance(v, str) else ""
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", code):
            raise ValueError(f"Invalid HEX color code '{code}'. Must be in format #RRGGBB.")
        return code.upper()


# -----------------------------------------------------------------------------
# Supervisor Schemas
# -----------------------------------------------------------------------------

class SupervisorTaskPlan(BaseModel):
    """Initial strategic task decomposition and delegation created by Supervisor Agent."""
    event_summary: str = Field(..., description="High-level executive vision and strategic positioning for the event")
    market_tier: str = Field(default="Metro", description="City classification: Metro, Tier-2, or Regional")
    assigned_tasks: Dict[str, str] = Field(
        ...,
        description="Explicit directives delegated to each worker agent: theme_agent, venue_agent, catering_agent, budget_agent, schedule_agent"
    )
    key_constraints: List[str] = Field(
        default_factory=list,
        description="Key constraints (budget ceiling, dietary sensitivities, timing curfew, weather precautions)"
    )
    delegation_notes: str = Field(default="", description="Guiding instructions for cross-agent consistency")
    source: str = Field(default="live", description="Execution source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Reason if fallback execution was used")


class SupervisorReviewOutput(BaseModel):
    """Supervisor Agent review of worker agent recommendations and budget feasibility."""
    approved: bool = Field(..., description="Whether the combined proposals meet quality and budget requirements")
    budget_compliant: bool = Field(default=False, description="Whether proposed total cost is within the user budget")
    revision_targets: List[str] = Field(
        default_factory=list,
        description="List of agent names that must revise their recommendations (e.g. ['catering_agent', 'theme_agent'])"
    )
    feedback_instructions: Dict[str, str] = Field(
        default_factory=dict,
        description="Targeted revision feedback assigned to each revising agent"
    )
    synthesis_notes: str = Field(default="", description="Evaluation summary of the combined plan")


# -----------------------------------------------------------------------------
# Worker Agent Schemas
# -----------------------------------------------------------------------------

class ThemeAgentOutput(BaseModel):
    """Structured output produced by Theme and Decoration Agent."""
    theme: str = Field(..., min_length=1, description="Creative, evocative, cohesive theme title")
    concept: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 aesthetic narrative points on color psychology, lighting mood, entrance drama, stage backdrop, and guest touchpoints"
    )
    palette: List[AgentPaletteColor] = Field(
        ...,
        min_length=1,
        description="4 to 5 cohesive colors with descriptive names, exact HEX codes, and assigned roles"
    )
    decoration: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 detailed decoration recommendations covering Entrance, Stage, Photo booth, Dining, Centerpieces, Lighting, and Florals. Each zone must include concept, materials, quantity, estimated cost range, setup, and lower-cost alternative."
    )
    decor_cost_estimate: float = Field(default=0.0, description="Estimated total cost for decoration package")
    rag_sources: List[str] = Field(default_factory=list, description="Reference documents retrieved from RAG for decor")
    source: str = Field(default="live", description="Generation source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Sanitized reason if fallback execution was used")


class VenueCandidate(BaseModel):
    name: str = Field(..., description="Venue or hotel name")
    address: str = Field(default="", description="Location or address")
    rating: Optional[float] = Field(default=None, description="Google Maps rating if available")
    suitability_notes: str = Field(default="", description="Why this venue fits event type and capacity")
    is_verified: bool = Field(default=False, description="Whether this is a Places-verified candidate or AI recommendation")


class VenueAgentOutput(BaseModel):
    """Structured output produced by Venue and Destination Agent."""
    venue_category: str = Field(..., description="Recommended venue category (Banquet Hall, Resort, Lawn, Auditorium)")
    space_requirements_sqft: int = Field(default=1500, description="Estimated minimum square footage needed")
    venue_guidance: List[str] = Field(
        ...,
        min_length=1,
        description="6 to 10 points covering space/sq ft requirements, seating configuration, power/DG backup, acoustics, accessibility, parking, weather contingency, and venue selection checklist"
    )
    recommended_candidates: List[VenueCandidate] = Field(
        default_factory=list,
        description="Candidate venues evaluated for this event"
    )
    venue_cost_estimate: float = Field(default=0.0, description="Estimated rental cost for venue space")
    source: str = Field(default="live", description="Generation source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Sanitized reason if fallback execution was used")


class CateringAgentOutput(BaseModel):
    """Structured output produced by Catering and Hospitality Agent."""
    service_style: str = Field(default="Buffet", description="Recommended service style (Buffet, Plated, Family Style, Cocktail)")
    catering: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 12 points detailing welcome drinks, starters, mains, breads, rice, desserts, live counters, Jain/vegan/gluten-free options, allergen protocols, portions, and rates"
    )
    estimated_per_person_rate: float = Field(default=0.0, description="Estimated catering rate per guest")
    catering_cost_estimate: float = Field(default=0.0, description="Estimated total catering spend")
    rag_sources: List[str] = Field(default_factory=list, description="Reference documents retrieved from RAG for catering")
    source: str = Field(default="live", description="Generation source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Sanitized reason if fallback execution was used")


class BudgetAgentOutput(BaseModel):
    """Structured output produced by Budget Management Agent."""
    cost_estimates: Dict[str, float] = Field(
        ...,
        description="Sanitized non-negative allocations across Venue, Catering, Decoration, Entertainment, Photography, Invitations, Logistics, Contingency"
    )
    total_allocated: float = Field(..., description="Sum of all allocated category costs")
    budget_limit: float = Field(..., description="User's total budget ceiling")
    remaining_buffer: float = Field(default=0.0, description="Unallocated remaining amount or zero if fully allocated")
    variance: float = Field(default=0.0, description="Difference between budget limit and total allocated")
    is_within_budget: bool = Field(default=True, description="True if total allocated <= budget limit")
    utilization_percent: float = Field(default=100.0, description="Budget utilization percentage")
    saving_tips: List[str] = Field(
        ...,
        min_length=1,
        description="5 to 8 practical, actionable money-saving strategies"
    )
    suggested_reallocations: Dict[str, str] = Field(
        default_factory=dict,
        description="Specific cost-reduction suggestions per domain if budget is exceeded"
    )
    source: str = Field(default="python_authority", description="Calculation source: python_authority")
    tips_source: str = Field(default="live", description="Tips commentary source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Sanitized reason if LLM tips fell back")


class ScheduleAgentOutput(BaseModel):
    """Structured output produced by Schedule and Timeline Agent."""
    schedule: List[str] = Field(
        ...,
        min_length=1,
        description="8 to 15 chronological milestones with time, activity, duration, lead coordinator, and dependencies"
    )
    checklist: List[str] = Field(
        ...,
        min_length=1,
        description="12 to 20 actionable checklist items grouped across 4 weeks before, 1 week before, 1 day before, event day, and after event"
    )
    invitation: str = Field(
        ...,
        min_length=1,
        description="Full invitation text containing both a formal draft and a concise WhatsApp invite with RSVP and arrival details"
    )
    source: str = Field(default="live", description="Generation source: live, demo, or fallback")
    fallback_reason: Optional[str] = Field(default=None, description="Sanitized reason if fallback execution was used")
