"""Event Supervisor Agent: strategic delegation, cross-agent evaluation, revision management, and final synthesis."""
import logging
from typing import Dict, Any, Optional, List

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.schemas import EventPlanSchema
from ai.agents.schemas import (
    SupervisorTaskPlan,
    SupervisorReviewOutput,
    ThemeAgentOutput,
    VenueAgentOutput,
    CateringAgentOutput,
    BudgetAgentOutput,
    ScheduleAgentOutput,
)
from ai.agents.prompts import SUPERVISOR_DELEGATION_PROMPT, SUPERVISOR_REVIEW_PROMPT
from agents.demo_plan import build_demo_plan

logger = logging.getLogger(__name__)


class EventSupervisorAgent:
    """Senior Event Director and Supervisor Agent coordinating worker agents."""

    @staticmethod
    def plan_and_delegate(
        event_data: Dict[str, Any],
        model: Optional[str] = None,
    ) -> SupervisorTaskPlan:
        """Analyze event requirements and formulate strategic task directives for worker agents."""
        budget = float(event_data.get("budget", 100000.0))
        currency = str(event_data.get("currency", "₹")).strip()
        location = str(event_data.get("location", "")).strip()
        event_type = str(event_data.get("type", "Birthday")).strip()
        is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

        # Classify market tier
        loc_lower = location.lower()
        is_metro = any(city in loc_lower for city in ["mumbai", "delhi", "bangalore", "bengaluru", "hyderabad", "chennai", "kolkata"])
        is_tier2 = any(city in loc_lower for city in ["pune", "ahmedabad", "jaipur", "kochi", "coimbatore", "chandigarh", "lucknow", "surat", "indore"])
        market_tier = "Metro" if is_metro else ("Tier-2" if is_tier2 else "Regional")

        # 1. Deterministic offline fallback if demo or no key
        if is_demo:
            return SupervisorTaskPlan(
                event_summary=f"A bespoke {event_type} celebration in {location or 'Central District'} balancing hospitality and operational elegance.",
                market_tier=market_tier,
                assigned_tasks={
                    "theme_agent": f"Develop an evocative theme, 5-role palette, and 8–12 zone decor plan reflecting {event_type} aesthetics.",
                    "venue_agent": f"Formulate spatial criteria and parking/acoustics for {event_data.get('guests', 50)} seated guests in {location or market_tier}.",
                    "catering_agent": f"Design a complete Indian multi-course menu with dietary segregation within {currency}{budget*0.35:,.0f}.",
                    "budget_agent": f"Validate all category expenses strictly against the {currency}{budget:,.0f} budget cap.",
                    "schedule_agent": "Construct chronological run-of-show timeline, checklist, and personalized invitations.",
                },
                key_constraints=[
                    f"Strict budget ceiling of {currency}{budget:,.0f}",
                    "Dedicated Jain and allergen-safe food prep segregation",
                    "Local sound curfew compliance post 10:00 PM",
                ],
                delegation_notes="Ensure seamless visual and culinary alignment across all vendor deliverables.",
                source="demo",
            )

        # 2. LLM Planning Execution with Gemini
        venue = event_data.get("selected_venue")
        venue_info = f"{venue['name']} ({venue.get('address') or 'verified'})" if isinstance(venue, dict) and venue.get("name") else "None selected"

        inputs = {
            "name": str(event_data.get("name", "")).strip(),
            "type": event_type,
            "location": location or "India",
            "date": str(event_data.get("date", "2026-12-01")).strip(),
            "guests": int(event_data.get("guests", 50)),
            "budget": budget,
            "currency": currency,
            "theme": str(event_data.get("theme", "")).strip() or "Open to suggestions",
            "palette_preference": str(event_data.get("palette_preference", "")).strip() or "Harmonious",
            "venue_type": str(event_data.get("venue_type", "Indoor")).strip(),
            "cuisine": str(event_data.get("cuisine", "")).strip() or "Standard celebratory menu",
            "dietary": str(event_data.get("dietary", "")).strip() or "Standard options",
            "decoration_preferences": str(event_data.get("decoration_preferences", "")).strip() or "Elegant",
            "entertainment_preferences": str(event_data.get("entertainment_preferences", "")).strip() or "Appropriate",
            "additional_instructions": str(event_data.get("additional_instructions", "")).strip() or "None",
            "selected_venue_info": venue_info,
        }

        try:
            llm = get_gemini_llm(model=model)
            structured_llm = llm.with_structured_output(SupervisorTaskPlan)
            chain = SUPERVISOR_DELEGATION_PROMPT | structured_llm
            plan: SupervisorTaskPlan = chain.invoke(inputs)
            plan.source = "live"
            plan.fallback_reason = None
            return plan
        except Exception as exc:
            logger.warning("Supervisor planning LLM call failed: %s; using deterministic fallback", exc)
            return SupervisorTaskPlan(
                event_summary=f"A bespoke {event_type} celebration in {location} designed for practical excellence.",
                market_tier=market_tier,
                assigned_tasks={
                    "theme_agent": "Develop theme, palette, and decoration zones.",
                    "venue_agent": "Formulate space, acoustics, and parking criteria.",
                    "catering_agent": "Design culinary menu and dietary protocols.",
                    "budget_agent": "Validate expenditures against total budget.",
                    "schedule_agent": "Construct run of show and checklist.",
                },
                key_constraints=[f"Budget cap: {currency}{budget:,.0f}"],
                delegation_notes="Maintain consistent aesthetic and budget discipline.",
                source="fallback",
                fallback_reason=friendly_langchain_error(exc),
            )

    @staticmethod
    def review_and_evaluate(
        event_data: Dict[str, Any],
        theme_output: ThemeAgentOutput,
        venue_output: VenueAgentOutput,
        catering_output: CateringAgentOutput,
        budget_output: BudgetAgentOutput,
        revision_count: int = 0,
        max_revisions: int = 2,
        model: Optional[str] = None,
    ) -> SupervisorReviewOutput:
        """Evaluate worker proposals, verify budget compliance, and request revisions if necessary."""
        budget_limit = float(event_data.get("budget", 100000.0))
        currency = str(event_data.get("currency", "₹")).strip()
        is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

        # Check budget variance
        is_within_budget = budget_output.is_within_budget and (budget_output.total_allocated <= budget_limit + 1.0)
        revisions_remain = revision_count < max_revisions

        # If already within budget or reached max revisions, approve
        if is_within_budget or not revisions_remain:
            approval_msg = "Plan approved within budget." if is_within_budget else "Plan approved after reaching maximum revision limit with deterministic budget normalization."
            return SupervisorReviewOutput(
                approved=True,
                budget_compliant=is_within_budget,
                revision_targets=[],
                feedback_instructions={},
                synthesis_notes=approval_msg,
            )

        # Budget exceeded and revisions remain: formulate targeted revision requests
        revision_targets = ["catering_agent", "theme_agent"]
        overrun = abs(budget_output.variance)
        feedback = {
            "catering_agent": f"Please optimize catering menu courses or select in-season regional ingredients to reduce catering spend by approximately {currency}{overrun*0.55:,.0f}.",
            "theme_agent": f"Please simplify floral production or stage lighting rigging to reduce decor expenditure by approximately {currency}{overrun*0.45:,.0f}.",
        }

        # Optional LLM evaluation for richer feedback
        if not is_demo:
            try:
                inputs = {
                    "name": str(event_data.get("name", "")).strip(),
                    "type": str(event_data.get("type", "Birthday")).strip(),
                    "location": str(event_data.get("location", "")).strip(),
                    "guests": int(event_data.get("guests", 50)),
                    "budget": budget_limit,
                    "currency": currency,
                    "revision_count": revision_count + 1,
                    "max_revisions": max_revisions,
                    "theme_name": theme_output.theme,
                    "decor_spend": theme_output.decor_cost_estimate,
                    "venue_summary": venue_output.venue_category,
                    "venue_spend": venue_output.venue_cost_estimate,
                    "catering_service": catering_output.service_style,
                    "catering_spend": catering_output.catering_cost_estimate,
                    "total_allocated": budget_output.total_allocated,
                    "variance": budget_output.variance,
                    "is_within_budget": is_within_budget,
                    "budget_notes": "; ".join(budget_output.saving_tips[:2]),
                }
                llm = get_gemini_llm(model=model)
                structured_llm = llm.with_structured_output(SupervisorReviewOutput)
                chain = SUPERVISOR_REVIEW_PROMPT | structured_llm
                review: SupervisorReviewOutput = chain.invoke(inputs)
                return review
            except Exception as exc:
                logger.info("Supervisor review LLM call note: %s; using deterministic revision directives", exc)

        return SupervisorReviewOutput(
            approved=False,
            budget_compliant=False,
            revision_targets=revision_targets,
            feedback_instructions=feedback,
            synthesis_notes=f"Budget exceeded by {currency}{overrun:,.0f}. Requesting targeted revisions from Catering and Theme agents.",
        )

    @staticmethod
    def synthesize_final_plan(
        event_data: Dict[str, Any],
        theme_output: ThemeAgentOutput,
        venue_output: VenueAgentOutput,
        catering_output: CateringAgentOutput,
        budget_output: BudgetAgentOutput,
        schedule_output: ScheduleAgentOutput,
        supervisor_plan: Optional[SupervisorTaskPlan] = None,
    ) -> Dict[str, Any]:
        """Synthesize all approved worker agent outputs into a unified dictionary conforming to EventPlanSchema."""
        name = str(event_data.get("name", "Celebration")).strip()
        event_type = str(event_data.get("type", "Event")).strip()
        location = str(event_data.get("location", "India")).strip()
        guests = int(event_data.get("guests", 50))
        budget = float(event_data.get("budget", 100000.0))
        currency = str(event_data.get("currency", "₹")).strip()

        # Generate 7-point comprehensive executive overview synthesizing all domains
        theme_title = theme_output.theme if theme_output else "Celebration"
        overview = [
            f"Event Concept: A bespoke {event_type} gathering curated for {name}, blending contemporary hospitality with structured operational excellence in {location}.",
            f"Core Objectives: Provide a seamless, memorable experience for {guests} guests while maintaining strict alignment with the {currency}{budget:,.0f} budget cap.",
            f"Thematic Narrative: The '{theme_title}' design direction establishes an elegant visual identity across all guest interaction portals.",
            f"Spatial Configuration: Recommended setting in a {venue_output.venue_category if venue_output else 'banquet hall'} providing comfortable dining flow and accessibility.",
            f"Culinary & Hospitality Experience: Featuring a {catering_output.service_style if catering_output else 'buffet'} service with dedicated allergen labeling and Jain meal segregation.",
            f"Entertainment & Run-of-Show: Chronologically paced timeline ensuring smooth guest arrival, celebratory toasts, dinner service, and musical entertainment.",
            f"Operational Discipline: Managed under a multi-agent architectural framework guaranteeing numerical budget reconciliation and risk management.",
        ]

        # Gather RAG sources from all worker agents
        combined_sources: List[str] = []
        for agent_out in [theme_output, catering_output]:
            if agent_out and getattr(agent_out, "rag_sources", None):
                for s in agent_out.rag_sources:
                    if s and s not in combined_sources:
                        combined_sources.append(s)

        # Evaluate actual execution source of every agent without masking fallbacks
        is_demo_request = bool(event_data.get("demo", False))
        sup_source = getattr(supervisor_plan, "source", "live") if supervisor_plan else ("demo" if is_demo_request else "live")
        sup_reason = getattr(supervisor_plan, "fallback_reason", None) if supervisor_plan else None
        agent_statuses: Dict[str, Dict[str, Any]] = {
            "supervisor_agent": {"source": sup_source, "fallback_reason": sup_reason},
            "theme_agent": {"source": getattr(theme_output, "source", "live"), "fallback_reason": getattr(theme_output, "fallback_reason", None)},
            "venue_agent": {"source": getattr(venue_output, "source", "live"), "fallback_reason": getattr(venue_output, "fallback_reason", None)},
            "catering_agent": {"source": getattr(catering_output, "source", "live"), "fallback_reason": getattr(catering_output, "fallback_reason", None)},
            "budget_agent": {
                "source": getattr(budget_output, "source", "python_authority"),
                "tips_source": getattr(budget_output, "tips_source", "live"),
                "fallback_reason": getattr(budget_output, "fallback_reason", None),
            },
            "schedule_agent": {"source": getattr(schedule_output, "source", "live"), "fallback_reason": getattr(schedule_output, "fallback_reason", None)},
        }

        generative_keys = ["supervisor_agent", "theme_agent", "venue_agent", "catering_agent", "schedule_agent"]
        fallback_agents: List[str] = []
        if not is_demo_request:
            for k in generative_keys:
                if agent_statuses[k]["source"] != "live":
                    fallback_agents.append(k)
            if agent_statuses["budget_agent"].get("tips_source") not in ("live", "python_authority"):
                fallback_agents.append("budget_agent_tips")

        if is_demo_request:
            overall_source = "demo"
        elif not fallback_agents:
            overall_source = "live"
        elif any(agent_statuses[k]["source"] == "live" for k in generative_keys):
            overall_source = "partial_fallback"
        else:
            overall_source = "fallback"

        final_dict: Dict[str, Any] = {
            "overview": overview,
            "theme": theme_output.theme,
            "concept": theme_output.concept,
            "palette": [
                {"name": c.name, "hex": c.hex, "role": getattr(c, "role", "Primary")}
                for c in theme_output.palette
            ],
            "decoration": theme_output.decoration,
            "venue_guidance": venue_output.venue_guidance,
            "catering": catering_output.catering,
            "entertainment": [
                "Master of Ceremonies (Emcee): Professional host leading welcoming protocols, guest introductions, and celebratory highlights.",
                "Live Audio & Sound System: Calibrated sound console with powered tops, wireless UHF microphones, and curated background music.",
                "Interactive Celebration Activities: Customized storytelling, celebratory toasts, and interactive guest trivia.",
                "Photography & Memory Corner: Dedicated candid photographer capturing spontaneous moments and formal portraits.",
                "Sound Curfew Adherence: Ambient music levels calibrated below 75dB, transitioning to soft background sound post 10:00 PM.",
            ],
            "schedule": schedule_output.schedule,
            "checklist": schedule_output.checklist,
            "invitation": schedule_output.invitation,
            "cost_estimates": budget_output.cost_estimates,
            "saving_tips": budget_output.saving_tips,
            "source": overall_source,
            "agent_statuses": agent_statuses,
            "fallback_agents": fallback_agents,
            "rag_sources": combined_sources,
            "grounded_with_rag": len(combined_sources) > 0,
            "retrieved_chunks": [],
            # Detailed individual agent outputs for UI / API transparency
            "agent_outputs": {
                "supervisor_plan": supervisor_plan.model_dump() if supervisor_plan else None,
                "theme_agent": theme_output.model_dump() if theme_output else None,
                "venue_agent": venue_output.model_dump() if venue_output else None,
                "catering_agent": catering_output.model_dump() if catering_output else None,
                "budget_agent": budget_output.model_dump() if budget_output else None,
                "schedule_agent": schedule_output.model_dump() if schedule_output else None,
            },
        }

        # Validate against EventPlanSchema
        try:
            validated = EventPlanSchema(**final_dict)
            output = validated.model_dump()
            output["source"] = final_dict["source"]
            output["agent_statuses"] = final_dict["agent_statuses"]
            output["fallback_agents"] = final_dict["fallback_agents"]
            output["rag_sources"] = final_dict["rag_sources"]
            output["grounded_with_rag"] = final_dict["grounded_with_rag"]
            output["agent_outputs"] = final_dict["agent_outputs"]
            return output
        except Exception as exc:
            logger.warning("Final plan schema validation notice: %s; returning assembled dictionary", exc)
            return final_dict
