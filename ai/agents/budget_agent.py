"""Budget Management Agent implementation with deterministic Python calculation authority."""
import logging
from typing import Dict, Any, Optional

from config import GEMINI_API_KEY
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.agents.schemas import (
    BudgetAgentOutput,
    ThemeAgentOutput,
    VenueAgentOutput,
    CateringAgentOutput,
)
from ai.agents.prompts import BUDGET_AGENT_PROMPT
from utils.budget import calculate_budget, summarize_estimates

logger = logging.getLogger(__name__)


def run_budget_agent(
    event_data: Dict[str, Any],
    theme_output: Optional[ThemeAgentOutput] = None,
    venue_output: Optional[VenueAgentOutput] = None,
    catering_output: Optional[CateringAgentOutput] = None,
    supervisor_assignment: str = "",
    model: Optional[str] = None,
) -> BudgetAgentOutput:
    """Execute Budget Management Agent: uses Gemini for reasoning and Python for numerical authority."""
    budget_limit = float(event_data.get("budget", 100000.0))
    currency = str(event_data.get("currency", "₹")).strip()
    is_demo = event_data.get("demo", False) or not GEMINI_API_KEY

    # 1. Gather proposed expenditures from specialized domain worker agents
    proposed_decor = theme_output.decor_cost_estimate if theme_output else (budget_limit * 0.18)
    proposed_venue = venue_output.venue_cost_estimate if venue_output else (budget_limit * 0.25)
    proposed_catering = catering_output.catering_cost_estimate if catering_output else (budget_limit * 0.35)

    # Secondary allocations based on industry standard proportions
    proposed_entertainment = budget_limit * 0.10
    proposed_photography = budget_limit * 0.07
    proposed_logistics = budget_limit * 0.03
    proposed_contingency = budget_limit * 0.02

    unreconciled_estimates: Dict[str, float] = {
        "Venue": round(proposed_venue, 2),
        "Catering": round(proposed_catering, 2),
        "Decoration": round(proposed_decor, 2),
        "Entertainment": round(proposed_entertainment, 2),
        "Photography": round(proposed_photography, 2),
        "Logistics": round(proposed_logistics, 2),
        "Contingency": round(proposed_contingency, 2),
    }

    raw_total = sum(unreconciled_estimates.values())
    variance = round(budget_limit - raw_total, 2)
    is_within_budget = variance >= -0.01

    # 2. Reconcile estimates deterministically using Python budget authority
    # If within budget or in final pass, normalize to match the exact user budget
    normalized_summary = summarize_estimates(budget_limit, unreconciled_estimates)
    final_estimates = {cat: float(amt) for cat, amt in normalized_summary["categories"].items()}

    suggested_reallocations = {}
    if not is_within_budget:
        overrun = abs(variance)
        suggested_reallocations["Catering"] = f"Reduce catering package by approximately {currency}{overrun*0.5:,.0f} by optimizing courses or choosing seasonal ingredients."
        suggested_reallocations["Decoration"] = f"Scale back floral production or stage lighting by {currency}{overrun*0.35:,.0f}."
        suggested_reallocations["Venue"] = f"Inquire about off-peak rental hours or lower hall tariffs to save {currency}{overrun*0.15:,.0f}."

    # 3. Formulate saving tips
    default_saving_tips = [
        "Consolidate audiovisual and lighting production under a single vendor package to negotiate 10–15% equipment discounts.",
        "Select seasonal local florals (e.g. Marigolds, Carnations, local greens) over imported blooms to reduce floral decor costs by 20%.",
        "Confirm finalized dietary counts 10 days in advance to eliminate excess catering portions and plate wastage.",
        "Consider scheduling celebrations on weekdays or daytime slots for significant venue rental savings.",
        "Reserve a strict 3% contingency fund to cushion unexpected day-of transportation or technical requirements.",
    ]

    saving_tips = default_saving_tips
    tips_source = "demo" if is_demo else "fallback"
    fallback_reason = None

    # 4. Optional Gemini reasoning for contextual financial commentary
    if not is_demo:
        try:
            baseline = calculate_budget(budget_limit)
            inputs = {
                "budget": budget_limit,
                "currency": currency,
                "guests": int(event_data.get("guests", 50)),
                "type": str(event_data.get("type", "Birthday")),
                "location": str(event_data.get("location", "")),
                "decor_spend": proposed_decor,
                "venue_spend": proposed_venue,
                "catering_spend": proposed_catering,
                "baseline_allocations": str(baseline["categories"]),
                "supervisor_assignment": supervisor_assignment or "Perform financial variance analysis and optimize allocation.",
                "rag_reference_context": "Standard budget principles: Venue 25%, Catering 35%, Decor 18%, Entertainment 10%, Photography 7%, Contingency 5%.",
            }
            llm = get_gemini_llm(model=model)
            structured_llm = llm.with_structured_output(BudgetAgentOutput)
            chain = BUDGET_AGENT_PROMPT | structured_llm
            ai_budget: BudgetAgentOutput = chain.invoke(inputs)
            if ai_budget.saving_tips and len(ai_budget.saving_tips) >= 3:
                saving_tips = ai_budget.saving_tips
                tips_source = "live"
            else:
                tips_source = "live"
        except Exception as exc:
            logger.info("Budget Agent LLM commentary notice: %s; relying on deterministic calculations", exc)
            tips_source = "fallback"
            fallback_reason = friendly_langchain_error(exc)

    return BudgetAgentOutput(
        cost_estimates=final_estimates,
        total_allocated=normalized_summary["estimated_total"],
        budget_limit=budget_limit,
        remaining_buffer=normalized_summary["remaining"],
        variance=variance,
        is_within_budget=is_within_budget,
        utilization_percent=normalized_summary["utilization_percent"],
        saving_tips=saving_tips,
        suggested_reallocations=suggested_reallocations,
        source="python_authority",
        tips_source=tips_source,
        fallback_reason=fallback_reason,
    )
