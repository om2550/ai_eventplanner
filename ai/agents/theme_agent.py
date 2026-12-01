"""Theme and Decoration Specialist Agent implementation."""
import logging
from typing import Dict, Any, Optional

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error, friendly_langchain_error
from ai.agents.schemas import ThemeAgentOutput, AgentPaletteColor
from ai.agents.prompts import THEME_AGENT_PROMPT
from agents.demo_plan import build_demo_plan
from rag.retriever import format_retrieved_context

logger = logging.getLogger(__name__)


def run_theme_agent(
    event_data: Dict[str, Any],
    supervisor_assignment: str = "",
    revision_feedback: str = "",
    rag_service: Optional[Any] = None,
    model: Optional[str] = None,
    use_rag: bool = True,
) -> ThemeAgentOutput:
    """Execute Theme and Decoration Agent independently with RAG grounding."""
    budget = float(event_data.get("budget", 100000.0))
    decor_target = budget * 0.18
    is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

    # 1. Deterministic offline fallback if in demo mode or without API key
    if is_demo:
        demo = build_demo_plan(event_data)
        palette = [
            AgentPaletteColor(name=c["name"], hex=c["hex"], role=c.get("role", "Primary"))
            for c in demo.get("palette", [])
        ]
        return ThemeAgentOutput(
            theme=demo["theme"],
            concept=demo["concept"],
            palette=palette,
            decoration=demo["decoration"],
            decor_cost_estimate=round(decor_target, 2),
            rag_sources=["knowledge_base/decor_and_themes.txt"],
            source="demo",
        )

    # 2. RAG Retrieval for Theme & Decoration
    rag_sources = []
    rag_context = "<REFERENCE_KNOWLEDGE_BASE>\nSTATUS: NO_DOCUMENTS_FOUND\n</REFERENCE_KNOWLEDGE_BASE>"
    if use_rag:
        try:
            if rag_service is None:
                from rag.service import default_rag_service
                service = default_rag_service
            else:
                service = rag_service
            q = f"{event_data.get('theme', '')} {event_data.get('type', '')} decoration lighting stage backdrop florals"
            hits = service.search(query=q, category="decoration", top_k=3)
            if hits:
                rag_context = format_retrieved_context(hits)
                for h in hits:
                    src = h.get("source") or h.get("filename")
                    if src and src not in rag_sources:
                        rag_sources.append(src)
        except Exception as exc:
            logger.warning("Theme Agent RAG retrieval notice: %s", exc)

    # 3. LLM Execution with Gemini
    inputs = {
        "name": str(event_data.get("name", "")).strip(),
        "type": str(event_data.get("type", "Birthday")).strip(),
        "location": str(event_data.get("location", "")).strip(),
        "guests": int(event_data.get("guests", 50)),
        "budget": budget,
        "currency": str(event_data.get("currency", "₹")).strip(),
        "decor_target": decor_target,
        "theme_preference": str(event_data.get("theme", "")).strip() or "Open to suggestions",
        "palette_preference": str(event_data.get("palette_preference", "")).strip() or "Harmonious",
        "decoration_preferences": str(event_data.get("decoration_preferences", "")).strip() or "Elegant",
        "venue_type": str(event_data.get("venue_type", "Indoor")).strip(),
        "supervisor_assignment": supervisor_assignment or "Design a cohesive aesthetic theme, palette, and decoration zones.",
        "revision_feedback": revision_feedback or "None. Initial proposal.",
        "rag_reference_context": rag_context,
    }

    try:
        llm = get_gemini_llm(model=model)
        structured_llm = llm.with_structured_output(ThemeAgentOutput)
        chain = THEME_AGENT_PROMPT | structured_llm
        output: ThemeAgentOutput = chain.invoke(inputs)
        output.source = "live"
        if not output.rag_sources and rag_sources:
            output.rag_sources = rag_sources
        if output.decor_cost_estimate <= 0:
            output.decor_cost_estimate = round(decor_target, 2)
        return output
    except Exception as exc:
        logger.warning("Theme Agent LLM generation failed: %s; falling back to deterministic theme", exc)
        demo = build_demo_plan(event_data)
        palette = [
            AgentPaletteColor(name=c["name"], hex=c["hex"], role=c.get("role", "Primary"))
            for c in demo.get("palette", [])
        ]
        return ThemeAgentOutput(
            theme=demo["theme"],
            concept=demo["concept"],
            palette=palette,
            decoration=demo["decoration"],
            decor_cost_estimate=round(decor_target, 2),
            rag_sources=rag_sources or ["knowledge_base/decor_and_themes.txt"],
            source="fallback",
            fallback_reason=friendly_langchain_error(exc),
        )
