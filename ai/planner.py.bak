"""LangChain-based event planner service with structured output and modular AI sub-tasks."""
import logging
from typing import Dict, Any, List, Optional

from ai.schemas import EventPlanSchema
from ai.llm import get_gemini_llm
from ai.prompts import (
    EVENT_PLAN_PROMPT, THEME_PROMPT, INVITATION_PROMPT,
    SCHEDULE_PROMPT, CHECKLIST_PROMPT
)
from utils.budget import summarize_estimates

logger = logging.getLogger(__name__)


def _format_event_inputs(event: Dict[str, Any]) -> Dict[str, Any]:
    """Prepare inputs for LangChain prompt templates."""
    venue = event.get("selected_venue")
    if isinstance(venue, dict) and venue.get("name"):
        venue_info = f"{venue['name']} ({venue.get('address') or 'no address provided'})"
    else:
        venue_info = "None selected (provide general venue guidance)"

    return {
        "name": str(event.get("name", "")).strip(),
        "type": str(event.get("type", "Birthday")).strip(),
        "location": str(event.get("location", "")).strip(),
        "date": str(event.get("date", "")).strip(),
        "guests": int(event.get("guests", 50)),
        "budget": float(event.get("budget", 100000.0)),
        "currency": str(event.get("currency", "₹")).strip(),
        "theme": str(event.get("theme", "")).strip() or "Open to suggestions",
        "palette_preference": str(event.get("palette_preference", "")).strip() or "Harmonious with theme",
        "venue_type": str(event.get("venue_type", "Indoor")).strip(),
        "cuisine": str(event.get("cuisine", "")).strip() or "Standard celebratory menu",
        "dietary": str(event.get("dietary", "")).strip() or "Standard options",
        "decoration_preferences": str(event.get("decoration_preferences", "")).strip() or "Elegant and tasteful",
        "entertainment_preferences": str(event.get("entertainment_preferences", "")).strip() or "Appropriate for occasion",
        "additional_instructions": str(event.get("additional_instructions", "")).strip() or "None",
        "selected_venue_info": venue_info,
    }


def generate_event_plan(
    event: Dict[str, Any],
    model: Optional[str] = None,
    use_rag: bool = True,
    rag_service: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generate a complete structured event plan using LangChain ChatGoogleGenerativeAI with Pydantic output, optionally grounded in ChromaDB RAG context."""
    inputs = _format_event_inputs(event)

    # Retrieve RAG context if enabled
    rag_sources: List[str] = []
    grounded_with_rag = False
    reference_context = (
        "<REFERENCE_KNOWLEDGE_BASE>\n"
        "STATUS: NO_DOCUMENTS_FOUND\n"
        "Note: General event planning principles should be used as no reference context was retrieved.\n"
        "</REFERENCE_KNOWLEDGE_BASE>"
    )

    if use_rag:
        try:
            from rag.service import default_rag_service
            service = rag_service or default_rag_service
            rag_result = service.retrieve_context_for_event(event)
            reference_context = rag_result.get("context_text", reference_context)
            rag_sources = rag_result.get("sources", [])
            grounded_with_rag = rag_result.get("has_knowledge", False)
        except Exception as exc:
            logger.warning("RAG retrieval skipped due to notice: %s", exc)

    inputs["rag_reference_context"] = reference_context
    llm = get_gemini_llm(model=model)

    # Use LangChain structured output with our strict Pydantic EventPlanSchema
    structured_llm = llm.with_structured_output(EventPlanSchema)
    chain = EVENT_PLAN_PROMPT | structured_llm

    try:
        parsed_plan: EventPlanSchema = chain.invoke(inputs)
    except Exception as exc:
        logger.warning("LangChain event plan generation failed: %s", exc)
        raise

    plan_dict = parsed_plan.model_dump()
    plan_dict["source"] = "live"
    plan_dict["rag_sources"] = rag_sources
    plan_dict["grounded_with_rag"] = grounded_with_rag
    plan_dict["retrieved_chunks"] = rag_result.get("chunks", []) if use_rag and "rag_result" in locals() else []

    # Deterministic budget sanity check using existing Python budget module
    try:
        summarize_estimates(inputs["budget"], plan_dict["cost_estimates"])
    except Exception as exc:
        logger.warning("Budget estimate sanity summary notice: %s", exc)

    return plan_dict


# -----------------------------------------------------------------------------
# Modular Focused AI Sub-Tasks
# -----------------------------------------------------------------------------

def generate_theme_and_concept(event: Dict[str, Any], model: Optional[str] = None) -> str:
    """Generate focused creative theme recommendations."""
    inputs = _format_event_inputs(event)
    llm = get_gemini_llm(model=model)
    chain = THEME_PROMPT | llm
    response = chain.invoke(inputs)
    return getattr(response, "content", str(response)).strip()


def generate_invitation(event: Dict[str, Any], theme: str, model: Optional[str] = None) -> str:
    """Generate custom invitation wording."""
    inputs = _format_event_inputs(event)
    inputs["theme"] = theme
    llm = get_gemini_llm(model=model)
    chain = INVITATION_PROMPT | llm
    response = chain.invoke(inputs)
    return getattr(response, "content", str(response)).strip()


def generate_schedule(event: Dict[str, Any], model: Optional[str] = None) -> str:
    """Generate a chronological run-of-show schedule."""
    inputs = _format_event_inputs(event)
    llm = get_gemini_llm(model=model)
    chain = SCHEDULE_PROMPT | llm
    response = chain.invoke(inputs)
    return getattr(response, "content", str(response)).strip()


def generate_checklist(event: Dict[str, Any], model: Optional[str] = None) -> str:
    """Generate an event preparation checklist."""
    inputs = _format_event_inputs(event)
    llm = get_gemini_llm(model=model)
    chain = CHECKLIST_PROMPT | llm
    response = chain.invoke(inputs)
    return getattr(response, "content", str(response)).strip()
