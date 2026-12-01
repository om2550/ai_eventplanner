"""Venue and Destination Specialist Agent implementation."""
import logging
from typing import Dict, Any, Optional, List

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.agents.schemas import VenueAgentOutput, VenueCandidate
from ai.agents.prompts import VENUE_AGENT_PROMPT
from agents.demo_plan import build_demo_plan
from utils.maps import search_places
from rag.retriever import format_retrieved_context

logger = logging.getLogger(__name__)


def run_venue_agent(
    event_data: Dict[str, Any],
    supervisor_assignment: str = "",
    revision_feedback: str = "",
    rag_service: Optional[Any] = None,
    model: Optional[str] = None,
    use_rag: bool = True,
) -> VenueAgentOutput:
    """Execute Venue and Destination Agent independently with Google Places & RAG integration."""
    guests = int(event_data.get("guests", 50))
    budget = float(event_data.get("budget", 100000.0))
    venue_target = budget * 0.25
    venue_type = str(event_data.get("venue_type", "Indoor")).strip()
    location = str(event_data.get("location", "")).strip()
    is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

    # 1. Evaluate Places Candidates
    candidates: List[VenueCandidate] = []
    selected_venue = event_data.get("selected_venue")
    if isinstance(selected_venue, dict) and selected_venue.get("name"):
        candidates.append(VenueCandidate(
            name=selected_venue["name"],
            address=selected_venue.get("address", location),
            rating=selected_venue.get("rating"),
            suitability_notes="User-selected Places candidate. Requires direct capacity & contract confirmation.",
            is_verified=True,
        ))
    elif location:
        try:
            places = search_places(f"{venue_type} banquet hall in {location}")
            for p in places[:3]:
                candidates.append(VenueCandidate(
                    name=p.get("name", "Banquet Hall"),
                    address=p.get("address", location),
                    rating=p.get("rating"),
                    suitability_notes=f"Candidate venue located in {location}.",
                    is_verified=True,
                ))
        except Exception as exc:
            logger.info("Google Places lookup note: %s", exc)

    # 2. Offline / Demo Mode Fallback
    if is_demo:
        demo = build_demo_plan(event_data)
        if not candidates:
            candidates.append(VenueCandidate(
                name=f"Premium {venue_type} Banquet Center",
                address=location or "Central District",
                suitability_notes=f"Recommended for {guests} guests with dedicated parking and generator backup.",
                is_verified=False,
            ))
        return VenueAgentOutput(
            venue_category=f"{venue_type} Banquet / Pavilion",
            space_requirements_sqft=max(1200, guests * 15),
            venue_guidance=demo["venue_guidance"],
            recommended_candidates=candidates,
            venue_cost_estimate=round(venue_target, 2),
            source="demo",
        )

    # 3. RAG Retrieval for Venue
    rag_context = "<REFERENCE_KNOWLEDGE_BASE>\nSTATUS: NO_DOCUMENTS_FOUND\n</REFERENCE_KNOWLEDGE_BASE>"
    if use_rag:
        try:
            if rag_service is None:
                from rag.service import default_rag_service
                service = default_rag_service
            else:
                service = rag_service
            q = f"{venue_type} venue space layout acoustics power parking accessibility"
            hits = service.search(query=q, category="venue_information", top_k=3)
            if hits:
                rag_context = format_retrieved_context(hits)
        except Exception as exc:
            logger.warning("Venue Agent RAG retrieval notice: %s", exc)

    # 4. LLM Execution with Gemini
    cand_info = "; ".join([f"{c.name} ({c.address})" for c in candidates]) if candidates else "None selected. Provide criteria."
    inputs = {
        "name": str(event_data.get("name", "")).strip(),
        "type": str(event_data.get("type", "Birthday")).strip(),
        "location": location,
        "guests": guests,
        "budget": budget,
        "currency": str(event_data.get("currency", "₹")).strip(),
        "venue_target": venue_target,
        "venue_type": venue_type,
        "selected_venue_info": cand_info,
        "supervisor_assignment": supervisor_assignment or "Formulate spatial criteria and venue recommendations.",
        "revision_feedback": revision_feedback or "None. Initial proposal.",
        "rag_reference_context": rag_context,
    }

    try:
        llm = get_gemini_llm(model=model)
        structured_llm = llm.with_structured_output(VenueAgentOutput)
        chain = VENUE_AGENT_PROMPT | structured_llm
        output: VenueAgentOutput = chain.invoke(inputs)
        output.source = "live"
        if not output.recommended_candidates and candidates:
            output.recommended_candidates = candidates
        if output.venue_cost_estimate <= 0:
            output.venue_cost_estimate = round(venue_target, 2)
        return output
    except Exception as exc:
        logger.warning("Venue Agent LLM generation failed: %s; using deterministic fallback", exc)
        demo = build_demo_plan(event_data)
        return VenueAgentOutput(
            venue_category=f"{venue_type} Banquet",
            space_requirements_sqft=max(1200, guests * 15),
            venue_guidance=demo["venue_guidance"],
            recommended_candidates=candidates,
            venue_cost_estimate=round(venue_target, 2),
            source="fallback",
            fallback_reason=friendly_langchain_error(exc),
        )
