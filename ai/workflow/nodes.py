"""StateGraph node implementations for multi-step AI event planning workflow."""
import logging
import re
from typing import Dict, Any, List, Optional

from ai.workflow.state import EventWorkflowState
from ai.schemas import EventPlanSchema, PaletteColorSchema
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.prompts import EVENT_PLAN_PROMPT
from config import GEMINI_API_KEY
from utils.validators import validate_event
from utils.budget import calculate_budget, summarize_estimates
from agents.demo_plan import build_demo_plan
from rag.retriever import format_retrieved_context

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Node 1: Input Validation
# -----------------------------------------------------------------------------

def validate_input_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Validate event parameters using existing validators (name, type, location, date, guests, budget)."""
    event_input = state.get("event_input", {})
    errors = validate_event(event_input)

    is_valid = len(errors) == 0
    error_msg = "; ".join(errors) if errors else None

    logger.info("Input validation node completed: is_valid=%s, error_count=%d", is_valid, len(errors))
    return {
        "is_valid": is_valid,
        "validation_errors": errors,
        "error_message": error_msg,
    }


# -----------------------------------------------------------------------------
# Node 2: Requirement Analysis
# -----------------------------------------------------------------------------

def requirement_analysis_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Analyze event scale, environment, culinary, and budget needs, preparing targeted RAG retrieval queries."""
    event_input = state.get("event_input", {})
    guests = int(event_input.get("guests", 50))
    budget = float(event_input.get("budget", 100000.0))
    event_type = str(event_input.get("type", "Event")).strip()
    theme = str(event_input.get("theme", "")).strip()
    cuisine = str(event_input.get("cuisine", "")).strip()
    venue_type = str(event_input.get("venue_type", "Indoor")).strip()
    location = str(event_input.get("location", "")).strip()
    dietary = str(event_input.get("dietary", "")).strip()
    tier = str(event_input.get("budget_tier", "balanced")).strip().lower()

    # Determine event scale classification
    if guests <= 30:
        scale = "intimate"
    elif guests <= 100:
        scale = "medium"
    else:
        scale = "large_gala"

    # Determine market tier (Metro vs Tier-2 vs Regional) for Indian event market context
    loc_lower = location.lower()
    is_metro = any(city in loc_lower for city in ["mumbai", "delhi", "bangalore", "bengaluru", "hyderabad", "chennai", "kolkata"])
    is_tier2 = any(city in loc_lower for city in ["pune", "ahmedabad", "jaipur", "kochi", "coimbatore", "chandigarh", "lucknow", "surat", "indore"])
    market_tier = "Metro" if is_metro else ("Tier-2" if is_tier2 else "Regional")

    analysis = {
        "scale": scale,
        "per_guest_budget": round(budget / max(1, guests), 2),
        "is_outdoor": "outdoor" in venue_type.lower() or "garden" in venue_type.lower(),
        "cuisine_specified": bool(cuisine),
        "theme_specified": bool(theme),
        "market_tier": market_tier,
        "budget_tier": tier,
    }

    # Construct domain-targeted queries for RAG knowledge retrieval
    retrieval_queries = [
        {"category": "event_planning", "query": f"{event_type} event space requirements, capacity planning, and fundamentals for {guests} guests in {location or market_tier}"},
        {"category": "venue_information", "query": f"{venue_type} venue layout, acoustics, electrical infrastructure, parking, and accessibility criteria"},
        {"category": "catering", "query": f"catering service styles, food portions per guest, vegetarian vegan Jain options, and dietary allergen protocols for {cuisine or event_type} {dietary}"},
        {"category": "decoration", "query": f"{theme or event_type} decor, entrance arch, stage backdrop, photo booth, lighting design, and floral styling"},
        {"category": "budgeting", "query": f"budget allocation percentages, contingency reserves, and cost optimization for {budget}"},
        {"category": "event_checklists", "query": f"{event_type} master timeline benchmarks, vendor coordination, and execution countdown checklist"},
    ]

    logger.info("Requirement analysis node completed: scale=%s, queries_count=%d", scale, len(retrieval_queries))
    return {
        "analysis": analysis,
        "retrieval_queries": retrieval_queries,
    }


# -----------------------------------------------------------------------------
# Node 3: RAG Retrieval
# -----------------------------------------------------------------------------

def rag_retrieval_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Retrieve relevant reference documents from ChromaDB, applying untrusted reference safety framing."""
    use_rag = state.get("use_rag", True)
    event_input = state.get("event_input", {})
    is_demo = event_input.get("demo", False) or not GEMINI_API_KEY
    rag_service = state.get("rag_service")

    if not use_rag:
        logger.info("RAG retrieval disabled in state; skipping vector search.")
        return {
            "retrieved_chunks": [],
            "rag_sources": [],
            "rag_context_text": (
                "<REFERENCE_KNOWLEDGE_BASE>\n"
                "STATUS: NO_DOCUMENTS_FOUND\n"
                "Note: RAG retrieval was skipped by user configuration. Rely on general creative planning principles.\n"
                "</REFERENCE_KNOWLEDGE_BASE>"
            ),
            "grounded_with_rag": False,
        }

    retrieval_queries = state.get("retrieval_queries", [])
    if rag_service is None:
        from rag.service import default_rag_service
        service = default_rag_service
    else:
        service = rag_service

    retrieved_chunks: List[Dict[str, Any]] = []
    seen_ids = set()
    seen_doc_counts: Dict[str, int] = {}

    for item in retrieval_queries:
        cat = item.get("category")
        q = item.get("query", "")
        try:
            hits = service.search(query=q, category=cat, top_k=3)
            for h in hits:
                cid = h.get("chunk_id")
                did = h.get("doc_id") or h.get("filename") or "doc"
                if cid and cid not in seen_ids:
                    # Enforce diversity across source documents
                    if seen_doc_counts.get(did, 0) < 3:
                        seen_ids.add(cid)
                        seen_doc_counts[did] = seen_doc_counts.get(did, 0) + 1
                        retrieved_chunks.append(h)
        except Exception as exc:
            logger.warning("RAG retrieval failed for category '%s': %s", cat, exc)

    # Sort chunks by similarity score descending
    retrieved_chunks.sort(key=lambda x: x.get("score", 0.0), reverse=True)
    # Target 8–14 relevant chunks across diverse domain knowledge
    top_chunks = retrieved_chunks[:12]

    sources: List[str] = []
    for c in top_chunks:
        src = c.get("source") or c.get("filename")
        if src and src not in sources:
            sources.append(src)

    has_knowledge = len(top_chunks) > 0
    rag_context_text = format_retrieved_context(top_chunks)

    logger.info("RAG retrieval node completed: chunks_found=%d, sources=%s", len(top_chunks), sources)
    return {
        "retrieved_chunks": top_chunks,
        "rag_sources": sources,
        "rag_context_text": rag_context_text,
        "grounded_with_rag": has_knowledge,
    }


# -----------------------------------------------------------------------------
# Node 4: Event Theme and Color Planning
# -----------------------------------------------------------------------------

def theme_and_palette_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Generate or refine creative theme, concept styling, and color palette with HEX validation."""
    event_input = state.get("event_input", {})
    model_override = state.get("model")
    rag_context = state.get("rag_context_text", "")

    # Check if running offline demo mode
    is_demo = event_input.get("demo", False) or not GEMINI_API_KEY

    if is_demo:
        demo = build_demo_plan(event_input)
        return {
            "theme": demo["theme"],
            "concept": demo["concept"],
            "palette": demo["palette"],
        }

    # Format inputs for LangChain
    from ai.planner import _format_event_inputs
    inputs = _format_event_inputs(event_input)
    inputs["rag_reference_context"] = rag_context

    llm = get_gemini_llm(model=model_override)
    structured_llm = llm.with_structured_output(EventPlanSchema)
    chain = EVENT_PLAN_PROMPT | structured_llm

    try:
        parsed: EventPlanSchema = chain.invoke(inputs)
        plan_dict = parsed.model_dump()
        return {
            "overview": plan_dict.get("overview") or [],
            "theme": plan_dict["theme"],
            "concept": plan_dict["concept"],
            "palette": plan_dict["palette"],
            # Pre-store intermediate sections to avoid repeated LLM calls across subsequent nodes
            "venue_guidance": plan_dict["venue_guidance"],
            "catering": plan_dict["catering"],
            "decoration": plan_dict["decoration"],
            "entertainment": plan_dict["entertainment"],
            "schedule": plan_dict["schedule"],
            "checklist": plan_dict["checklist"],
            "invitation": plan_dict["invitation"],
            "cost_estimates": plan_dict["cost_estimates"],
            "saving_tips": plan_dict["saving_tips"],
        }
    except Exception as exc:
        logger.warning("Theme and palette generation failed: %s; falling back to demo theme", exc)
        demo = build_demo_plan(event_input)
        return {
            "theme": demo["theme"],
            "concept": demo["concept"],
            "palette": demo["palette"],
            "error_message": f"AI generation warning: {friendly_langchain_error(exc)}",
        }


# -----------------------------------------------------------------------------
# Node 5: Venue, Catering and Decoration Planning
# -----------------------------------------------------------------------------

def venue_catering_decor_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Ensure venue guidance, catering menu, decor styling, and entertainment are populated and grounded."""
    event_input = state.get("event_input", {})

    # If already synthesized in node 4, validate and return
    venue_guidance = state.get("venue_guidance")
    catering = state.get("catering")
    decoration = state.get("decoration")
    entertainment = state.get("entertainment")

    if venue_guidance and catering and decoration and entertainment:
        return {
            "venue_guidance": venue_guidance,
            "catering": catering,
            "decoration": decoration,
            "entertainment": entertainment,
        }

    # Fallback to local deterministic templates
    demo = build_demo_plan(event_input)
    return {
        "venue_guidance": demo["venue_guidance"],
        "catering": demo["catering"],
        "decoration": demo["decoration"],
        "entertainment": demo["entertainment"],
    }


# -----------------------------------------------------------------------------
# Node 6: Schedule and Checklist Generation
# -----------------------------------------------------------------------------

def schedule_and_checklist_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Generate run-of-show schedule, preparation checklists, and custom invitation wording."""
    event_input = state.get("event_input", {})

    schedule = state.get("schedule")
    checklist = state.get("checklist")
    invitation = state.get("invitation")

    if schedule and checklist and invitation:
        return {
            "schedule": schedule,
            "checklist": checklist,
            "invitation": invitation,
        }

    demo = build_demo_plan(event_input)
    return {
        "schedule": demo["schedule"],
        "checklist": demo["checklist"],
        "invitation": demo["invitation"],
    }


# -----------------------------------------------------------------------------
# Node 7: Budget Calculation and Validation
# -----------------------------------------------------------------------------

def budget_calculation_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Perform deterministic Python budget arithmetic, never delegating calculations to Gemini."""
    event_input = state.get("event_input", {})
    total_budget = float(event_input.get("budget", 100000.0))
    raw_estimates = state.get("cost_estimates")

    # If LLM didn't provide cost estimates or provided invalid ones, allocate deterministically
    if not raw_estimates or not isinstance(raw_estimates, dict):
        allocated = calculate_budget(total_budget)
        cost_estimates = {cat: float(amt) for cat, amt in allocated["categories"].items()}
    else:
        # Sanitize cost estimates: non-negative floats rounded to 2 decimals
        cost_estimates = {}
        for cat, val in raw_estimates.items():
            try:
                num = max(0.0, float(val))
                cost_estimates[str(cat).strip()] = round(num, 2)
            except (ValueError, TypeError):
                continue
        if not cost_estimates:
            allocated = calculate_budget(total_budget)
            cost_estimates = {cat: float(amt) for cat, amt in allocated["categories"].items()}

    # Compute deterministic summary: total spent, remaining, overrun status
    summary = summarize_estimates(total_budget, cost_estimates)

    # Determine cost saving suggestions
    saving_tips = state.get("saving_tips")
    if not saving_tips or len(saving_tips) == 0:
        allocated = calculate_budget(total_budget)
        saving_tips = [
            "Consider flexible date booking to reduce venue rental charges.",
            "Choose locally in-season florals to optimize decoration spend.",
            "Streamline meal courses to avoid food surplus and reduce catering costs.",
        ]

    logger.info("Budget calculation node completed: total_budget=%.2f, estimated_total=%.2f", total_budget, summary.get("estimated_total", 0.0))
    return {
        "cost_estimates": cost_estimates,
        "saving_tips": saving_tips,
        "budget_summary": summary,
    }


# -----------------------------------------------------------------------------
# Node 8: Final Plan Assembly
# -----------------------------------------------------------------------------

def final_plan_assembly_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Assemble all planning outputs into a validated EventPlanSchema dictionary."""
    event_input = state.get("event_input", {})
    event_name = event_input.get("name", "Celebration")
    event_type = event_input.get("type", "Event")

    plan_dict = state.get("plan_dict") or {}
    overview = state.get("overview") or plan_dict.get("overview")
    if not overview or len(overview) == 0:
        overview = [
            f"A bespoke {event_type} celebration for {event_name} designed with practical excellence.",
            f"Theme: {state.get('theme', 'Celebration')} grounded in curated event planning principles.",
        ]

    # Format palette to match schema
    palette_data = state.get("palette") or plan_dict.get("palette", [])
    valid_palette = []
    for c in palette_data:
        if isinstance(c, dict) and "name" in c and "hex" in c:
            hex_code = c["hex"].strip().upper()
            if not hex_code.startswith("#"):
                hex_code = f"#{hex_code}"
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", hex_code):
                valid_palette.append({"name": c["name"], "hex": hex_code})

    if len(valid_palette) < 2:
        valid_palette = [
            {"name": "Champagne Gold", "hex": "#D4AF37"},
            {"name": "Warm Ivory", "hex": "#FDFBF7"},
        ]

    plan_payload = {
        "overview": overview,
        "theme": state.get("theme") or plan_dict.get("theme", f"Classic {event_type}"),
        "concept": state.get("concept") or plan_dict.get("concept") or ["Refined styling with cohesive atmosphere and attentive guest service."],
        "palette": valid_palette,
        "decoration": state.get("decoration") or plan_dict.get("decoration") or ["Ambient focal lighting and tasteful table styling."],
        "venue_guidance": state.get("venue_guidance") or plan_dict.get("venue_guidance") or ["Ensure adequate access routes and standard technical readiness."],
        "catering": state.get("catering") or plan_dict.get("catering") or ["Celebratory dining menu with dietary accommodations."],
        "entertainment": state.get("entertainment") or plan_dict.get("entertainment") or ["Curated background music matching event pacing."],
        "schedule": state.get("schedule") or plan_dict.get("schedule") or ["6:00 PM — Guest Arrival", "7:00 PM — Dinner Service", "9:00 PM — Closing Toasts"],
        "checklist": state.get("checklist") or plan_dict.get("checklist") or ["Confirm venue contract", "Finalize catering numbers", "Day-of vendor contact sheet"],
        "invitation": state.get("invitation") or plan_dict.get("invitation") or f"You are cordially invited to celebrate {event_name}.",
        "cost_estimates": state.get("cost_estimates") or plan_dict.get("cost_estimates") or {"venue": 25000.0, "catering": 35000.0},
        "saving_tips": state.get("saving_tips") or plan_dict.get("saving_tips") or ["Leverage seasonal elements to control costs."],
    }

    # Validate output against EventPlanSchema
    try:
        validated_schema = EventPlanSchema(**plan_payload)
        final_dict = validated_schema.model_dump()
    except Exception as exc:
        logger.warning("EventPlanSchema assembly validation notice: %s; using safe defaults", exc)
        demo = build_demo_plan(event_input)
        final_dict = demo

    # Attach RAG attribution metadata and source indicator
    is_demo = event_input.get("demo", False) or not GEMINI_API_KEY
    final_dict["source"] = "demo" if is_demo else "live"
    final_dict["rag_sources"] = state.get("rag_sources", [])
    final_dict["grounded_with_rag"] = state.get("grounded_with_rag", False)
    final_dict["retrieved_chunks"] = state.get("retrieved_chunks", [])

    logger.info("Final plan assembly node completed successfully: source=%s, grounded=%s", final_dict["source"], final_dict["grounded_with_rag"])
    return {
        "final_plan": final_dict,
    }


# -----------------------------------------------------------------------------
# Error Node
# -----------------------------------------------------------------------------

def error_handler_node(state: EventWorkflowState) -> Dict[str, Any]:
    """Capture validation or execution errors and prepare a safe, non-crashing final state."""
    error_msg = state.get("error_message") or "Event input requirements validation failed."
    logger.warning("Error handler node executed: %s", error_msg)
    return {
        "final_plan": None,
        "error_message": error_msg,
    }
