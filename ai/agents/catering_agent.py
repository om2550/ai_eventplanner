"""Catering and Hospitality Specialist Agent implementation."""
import logging
from typing import Dict, Any, Optional

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.agents.schemas import CateringAgentOutput
from ai.agents.prompts import CATERING_AGENT_PROMPT
from agents.demo_plan import build_demo_plan
from rag.retriever import format_retrieved_context

logger = logging.getLogger(__name__)


def run_catering_agent(
    event_data: Dict[str, Any],
    supervisor_assignment: str = "",
    revision_feedback: str = "",
    rag_service: Optional[Any] = None,
    model: Optional[str] = None,
    use_rag: bool = True,
) -> CateringAgentOutput:
    """Execute Catering and Hospitality Agent independently with RAG grounding."""
    guests = int(event_data.get("guests", 50))
    budget = float(event_data.get("budget", 100000.0))
    catering_target = budget * 0.35
    per_person_target = round(catering_target / max(1, guests), 2)
    is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

    # 1. Deterministic offline fallback if in demo mode or without API key
    if is_demo:
        demo = build_demo_plan(event_data)
        return CateringAgentOutput(
            service_style="Multi-Station Buffet & Live Counters",
            catering=demo["catering"],
            estimated_per_person_rate=per_person_target,
            catering_cost_estimate=round(catering_target, 2),
            rag_sources=["knowledge_base/catering_guide.txt"],
            source="demo",
        )

    # 2. RAG Retrieval for Catering & Dietary
    rag_sources = []
    rag_context = "<REFERENCE_KNOWLEDGE_BASE>\nSTATUS: NO_DOCUMENTS_FOUND\n</REFERENCE_KNOWLEDGE_BASE>"
    if use_rag:
        try:
            if rag_service is None:
                from rag.service import default_rag_service
                service = default_rag_service
            else:
                service = rag_service
            q = f"catering menu {event_data.get('cuisine', '')} {event_data.get('dietary', '')} food portions per guest vegetarian Jain allergens"
            hits = service.search(query=q, category="catering", top_k=3)
            if hits:
                rag_context = format_retrieved_context(hits)
                for h in hits:
                    src = h.get("source") or h.get("filename")
                    if src and src not in rag_sources:
                        rag_sources.append(src)
        except Exception as exc:
            logger.warning("Catering Agent RAG retrieval notice: %s", exc)

    # 3. LLM Execution with Gemini
    inputs = {
        "name": str(event_data.get("name", "")).strip(),
        "type": str(event_data.get("type", "Birthday")).strip(),
        "location": str(event_data.get("location", "")).strip(),
        "guests": guests,
        "currency": str(event_data.get("currency", "₹")).strip(),
        "catering_target": catering_target,
        "cuisine": str(event_data.get("cuisine", "")).strip() or "Standard celebratory menu",
        "dietary": str(event_data.get("dietary", "")).strip() or "Standard options",
        "supervisor_assignment": supervisor_assignment or "Design a complete culinary program with dietary segregation and per-person rates.",
        "revision_feedback": revision_feedback or "None. Initial proposal.",
        "rag_reference_context": rag_context,
    }

    try:
        llm = get_gemini_llm(model=model)
        structured_llm = llm.with_structured_output(CateringAgentOutput)
        chain = CATERING_AGENT_PROMPT | structured_llm
        output: CateringAgentOutput = chain.invoke(inputs)
        output.source = "live"
        if not output.rag_sources and rag_sources:
            output.rag_sources = rag_sources
        if output.catering_cost_estimate <= 0:
            output.catering_cost_estimate = round(catering_target, 2)
        if output.estimated_per_person_rate <= 0:
            output.estimated_per_person_rate = per_person_target
        return output
    except Exception as exc:
        logger.warning("Catering Agent LLM generation failed: %s; falling back to deterministic menu", exc)
        demo = build_demo_plan(event_data)
        return CateringAgentOutput(
            service_style="Multi-Station Buffet",
            catering=demo["catering"],
            estimated_per_person_rate=per_person_target,
            catering_cost_estimate=round(catering_target, 2),
            rag_sources=rag_sources or ["knowledge_base/catering_guide.txt"],
            source="fallback",
            fallback_reason=friendly_langchain_error(exc),
        )
