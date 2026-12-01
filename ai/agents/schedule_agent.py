"""Schedule and Timeline Specialist Agent implementation."""
import logging
from typing import Dict, Any, Optional

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.agents.schemas import (
    ScheduleAgentOutput,
    ThemeAgentOutput,
    VenueAgentOutput,
    CateringAgentOutput,
)
from ai.agents.prompts import SCHEDULE_AGENT_PROMPT
from agents.demo_plan import build_demo_plan

logger = logging.getLogger(__name__)


def run_schedule_agent(
    event_data: Dict[str, Any],
    theme_output: Optional[ThemeAgentOutput] = None,
    venue_output: Optional[VenueAgentOutput] = None,
    catering_output: Optional[CateringAgentOutput] = None,
    supervisor_assignment: str = "",
    model: Optional[str] = None,
) -> ScheduleAgentOutput:
    """Execute Schedule and Timeline Agent independently."""
    is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

    # 1. Deterministic offline fallback if in demo mode or without API key
    if is_demo:
        demo = build_demo_plan(event_data)
        return ScheduleAgentOutput(
            schedule=demo["schedule"],
            checklist=demo["checklist"],
            invitation=demo["invitation"],
            source="demo",
        )

    # 2. Extract approved context from predecessor worker agents
    theme_name = theme_output.theme if theme_output else "Celebration"
    catering_style = catering_output.service_style if catering_output else "Buffet"
    venue_summary = venue_output.venue_category if venue_output else "Banquet Hall"

    # 3. LLM Execution with Gemini
    inputs = {
        "name": str(event_data.get("name", "")).strip(),
        "type": str(event_data.get("type", "Birthday")).strip(),
        "location": str(event_data.get("location", "")).strip(),
        "date": str(event_data.get("date", "2026-12-01")).strip(),
        "guests": int(event_data.get("guests", 50)),
        "venue_type": str(event_data.get("venue_type", "Indoor")).strip(),
        "theme_name": theme_name,
        "catering_style": catering_style,
        "venue_summary": venue_summary,
        "supervisor_assignment": supervisor_assignment or "Construct minute-by-minute run of show, checklist, and invitations.",
    }

    try:
        llm = get_gemini_llm(model=model)
        structured_llm = llm.with_structured_output(ScheduleAgentOutput)
        chain = SCHEDULE_AGENT_PROMPT | structured_llm
        output: ScheduleAgentOutput = chain.invoke(inputs)
        output.source = "live"
        return output
    except Exception as exc:
        logger.warning("Schedule Agent LLM generation failed: %s; falling back to deterministic timeline", exc)
        demo = build_demo_plan(event_data)
        return ScheduleAgentOutput(
            schedule=demo["schedule"],
            checklist=demo["checklist"],
            invitation=demo["invitation"],
            source="fallback",
            fallback_reason=friendly_langchain_error(exc),
        )
