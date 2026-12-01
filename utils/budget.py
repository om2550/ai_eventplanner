"""Deterministic budget allocation, priority weighting, and multi-scenario analytics in pure Python arithmetic."""
import math
from typing import Dict, Any, Optional, List, Tuple

DEFAULT_ALLOCATIONS = {
    "Venue": 0.20,
    "Food and catering": 0.35,
    "Decoration": 0.15,
    "Entertainment": 0.10,
    "Photography": 0.08,
    "Invitations": 0.02,
    "Contingency": 0.10,
}

# Detailed event-type adapted allocations matching Phase 10 Requirement 2A
EVENT_TYPE_DETAILED_ALLOCATIONS: Dict[str, Dict[str, float]] = {
    "Wedding": {
        "Venue": 0.20,
        "Catering": 0.28,
        "Decoration": 0.14,
        "Photography and videography": 0.10,
        "Entertainment": 0.05,
        "Lighting and sound": 0.04,
        "Transportation": 0.03,
        "Accommodation": 0.04,
        "Invitations and printing": 0.02,
        "Event staff": 0.02,
        "Miscellaneous": 0.02,
        "Emergency contingency": 0.06,
    },
    "Corporate": {
        "Venue": 0.25,
        "Catering": 0.22,
        "Equipment": 0.12,
        "Lighting and sound": 0.08,
        "Event staff": 0.08,
        "Decoration": 0.05,
        "Photography and videography": 0.05,
        "Invitations and printing": 0.04,
        "Transportation": 0.03,
        "Miscellaneous": 0.02,
        "Emergency contingency": 0.06,
    },
    "Conference": {
        "Venue": 0.26,
        "Catering": 0.22,
        "Equipment": 0.13,
        "Lighting and sound": 0.08,
        "Event staff": 0.08,
        "Invitations and printing": 0.05,
        "Photography and videography": 0.04,
        "Decoration": 0.04,
        "Transportation": 0.02,
        "Miscellaneous": 0.02,
        "Emergency contingency": 0.06,
    },
    "Birthday": {
        "Venue": 0.18,
        "Catering": 0.32,
        "Decoration": 0.16,
        "Entertainment": 0.14,
        "Photography and videography": 0.06,
        "Lighting and sound": 0.03,
        "Invitations and printing": 0.02,
        "Miscellaneous": 0.03,
        "Emergency contingency": 0.06,
    },
    "College Fest": {
        "Entertainment": 0.28,
        "Lighting and sound": 0.18,
        "Venue": 0.15,
        "Equipment": 0.10,
        "Event staff": 0.08,
        "Decoration": 0.06,
        "Catering": 0.05,
        "Miscellaneous": 0.04,
        "Emergency contingency": 0.06,
    },
    "General": {
        "Venue": 0.20,
        "Catering": 0.30,
        "Decoration": 0.14,
        "Entertainment": 0.10,
        "Photography and videography": 0.08,
        "Lighting and sound": 0.05,
        "Invitations and printing": 0.02,
        "Event staff": 0.03,
        "Miscellaneous": 0.02,
        "Emergency contingency": 0.06,
    },
}


def get_base_allocations_for_type(event_type: str) -> Dict[str, float]:
    """Return category weights tailored to the specific event category."""
    clean_type = (event_type or "").strip().lower()
    for key, alloc in EVENT_TYPE_DETAILED_ALLOCATIONS.items():
        if key.lower() in clean_type or clean_type in key.lower():
            return dict(alloc)
    return dict(EVENT_TYPE_DETAILED_ALLOCATIONS["General"])


def apply_priority_weighting(
    base_allocations: Dict[str, float],
    priorities: Optional[Dict[str, int]] = None,
) -> Dict[str, float]:
    """Adjust category allocations based on user-specified priorities (1 to 5).
    
    Categories with higher priority get scaled up; others are normalized so sum == 1.0.
    """
    if not priorities:
        return dict(base_allocations)

    # Normalize category keys to map user priorities
    priority_map = {
        "catering": ["catering", "food and catering"],
        "decoration": ["decoration", "decor"],
        "venue": ["venue"],
        "photography": ["photography", "photography and videography"],
        "entertainment": ["entertainment"],
    }

    weighted = dict(base_allocations)
    for p_key, weight in priorities.items():
        if not isinstance(weight, (int, float)) or weight <= 0:
            continue
        scale_factor = 0.7 + (float(weight) * 0.15)  # 1 -> 0.85, 3 -> 1.15, 5 -> 1.45
        target_keys = priority_map.get(p_key.lower().strip(), [p_key])
        for cat in weighted:
            if any(t in cat.lower() for t in target_keys):
                weighted[cat] = weighted[cat] * scale_factor

    total_sum = sum(weighted.values())
    if total_sum <= 0:
        return dict(base_allocations)

    return {k: round(v / total_sum, 4) for k, v in weighted.items()}


def calculate_budget(total_budget: float, allocations: dict[str, float] | None = None) -> dict:
    """Deterministic basic budget calculation preserving full backward compatibility."""
    if isinstance(total_budget, bool) or not isinstance(total_budget, (int, float)) or not math.isfinite(total_budget) or total_budget <= 0:
        raise ValueError("Total budget must be a finite number greater than zero.")
    allocations = DEFAULT_ALLOCATIONS if allocations is None else allocations
    if not allocations or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in allocations.values()):
        raise ValueError("Allocations must be finite non-negative numbers.")
    allocation_sum = sum(allocations.values())
    if allocation_sum <= 0:
        raise ValueError("At least one allocation must be greater than zero.")
    rows = {
        category: round(total_budget * value / allocation_sum, 2)
        for category, value in allocations.items()
    }
    # Put rounding remainder in the last category so the total always reconciles.
    last = next(reversed(rows))
    rows[last] = round(rows[last] + total_budget - sum(rows.values()), 2)
    estimated_total = round(sum(rows.values()), 2)
    return {
        "categories": rows,
        "total_budget": round(total_budget, 2),
        "estimated_total": estimated_total,
        "remaining": round(total_budget - estimated_total, 2),
        "utilization_percent": round(estimated_total / total_budget * 100, 1),
        "over_budget": estimated_total > total_budget,
    }


def calculate_budget_advanced(
    total_budget: float,
    guests: int = 50,
    event_type: str = "Birthday",
    priorities: Optional[Dict[str, int]] = None,
    custom_allocations: Optional[Dict[str, float]] = None,
    currency: str = "₹",
) -> Dict[str, Any]:
    """Comprehensive budget calculation with event adaptation, priority weighting, and per-guest metrics."""
    if isinstance(total_budget, bool) or not isinstance(total_budget, (int, float)) or not math.isfinite(total_budget) or total_budget <= 0:
        raise ValueError("Total budget must be a finite number greater than zero.")
    guests = max(1, int(guests))

    # Base allocations
    if custom_allocations:
        base = dict(custom_allocations)
    else:
        base = get_base_allocations_for_type(event_type)

    if priorities and not custom_allocations:
        weights = apply_priority_weighting(base, priorities)
    else:
        weights = dict(base)

    weight_sum = sum(weights.values())
    if weight_sum <= 0:
        raise ValueError("Total weights must sum to a positive number.")

    # Compute category values with exact reconciliation
    category_amounts = {
        cat: round(total_budget * (w / weight_sum), 2)
        for cat, w in weights.items()
    }
    # Put rounding remainder in the last category
    last_cat = next(reversed(category_amounts))
    category_amounts[last_cat] = round(category_amounts[last_cat] + total_budget - sum(category_amounts.values()), 2)

    category_percentages = {
        cat: round((amount / total_budget) * 100.0, 1)
        for cat, amount in category_amounts.items()
    }

    # Extract contingency
    contingency_amount = 0.0
    for c_name, amt in category_amounts.items():
        if "contingency" in c_name.lower():
            contingency_amount += amt

    cost_per_guest = round(total_budget / guests, 2)
    catering_amount = sum(v for k, v in category_amounts.items() if "catering" in k.lower())
    catering_cost_per_guest = round(catering_amount / guests, 2) if catering_amount > 0 else 0.0

    return {
        "total_budget": round(total_budget, 2),
        "currency": currency,
        "guests": guests,
        "cost_per_guest": cost_per_guest,
        "catering_cost_per_guest": catering_cost_per_guest,
        "categories": category_amounts,
        "category_percentages": category_percentages,
        "contingency_amount": round(contingency_amount, 2),
        "contingency_percent": round((contingency_amount / total_budget) * 100.0, 1),
        "estimated_total": round(total_budget, 2),
        "remaining": 0.0,
        "estimated_savings": round(contingency_amount * 0.5, 2),  # Target saving baseline
        "is_reconciled": True,
    }


def generate_budget_scenarios(
    total_budget: float,
    guests: int = 50,
    event_type: str = "Birthday",
    priorities: Optional[Dict[str, int]] = None,
    currency: str = "₹",
) -> Dict[str, Any]:
    """Generate three deterministic budget scenarios: Economical, Balanced, and Premium."""
    base = get_base_allocations_for_type(event_type)
    if priorities:
        base = apply_priority_weighting(base, priorities)

    # 1. Economical Scenario (Lean venue/catering, +4% contingency buffer, higher focus on essentials)
    eco_weights = dict(base)
    for k in eco_weights:
        if "venue" in k.lower() or "catering" in k.lower():
            eco_weights[k] = eco_weights[k] * 0.88
        elif "contingency" in k.lower():
            eco_weights[k] = eco_weights[k] * 1.50
    eco_sum = sum(eco_weights.values())
    eco_norm = {k: v / eco_sum for k, v in eco_weights.items()}
    eco_plan = calculate_budget_advanced(total_budget * 0.85, guests, event_type, custom_allocations=eco_norm, currency=currency)

    # 2. Balanced Scenario (Full allocated budget, standard balanced distribution)
    balanced_plan = calculate_budget_advanced(total_budget, guests, event_type, priorities=priorities, currency=currency)

    # 3. Premium Scenario (Elevated venue/decor/catering tier, lean 4% contingency)
    prem_weights = dict(base)
    for k in prem_weights:
        if "venue" in k.lower() or "catering" in k.lower() or "decoration" in k.lower():
            prem_weights[k] = prem_weights[k] * 1.15
        elif "contingency" in k.lower():
            prem_weights[k] = prem_weights[k] * 0.70
    prem_sum = sum(prem_weights.values())
    prem_norm = {k: v / prem_sum for k, v in prem_weights.items()}
    prem_plan = calculate_budget_advanced(total_budget * 1.25, guests, event_type, custom_allocations=prem_norm, currency=currency)

    return {
        "economical": {
            "name": "Economical Plan",
            "tagline": "Budget-optimized essentials with maximum safety buffer",
            "total": eco_plan["total_budget"],
            "cost_per_guest": eco_plan["cost_per_guest"],
            "categories": eco_plan["categories"],
            "contingency": eco_plan["contingency_amount"],
            "savings_vs_budget": round(total_budget - eco_plan["total_budget"], 2),
            "description": "Reduces venue and dining tier by ~15% while expanding emergency buffer to 9%+. Best for cost-conscious, lean planning.",
        },
        "balanced": {
            "name": "Balanced Plan (Recommended)",
            "tagline": "Industry-standard distribution balancing guest experience and aesthetics",
            "total": balanced_plan["total_budget"],
            "cost_per_guest": balanced_plan["cost_per_guest"],
            "categories": balanced_plan["categories"],
            "contingency": balanced_plan["contingency_amount"],
            "savings_vs_budget": 0.0,
            "description": "Optimal market-tested allocation ensuring quality catering, tasteful decor, and comfortable guest amenities within exact budget.",
        },
        "premium": {
            "name": "Premium Plan",
            "tagline": "Elevated bespoke experience with luxury hospitality & custom styling",
            "total": prem_plan["total_budget"],
            "cost_per_guest": prem_plan["cost_per_guest"],
            "categories": prem_plan["categories"],
            "contingency": prem_plan["contingency_amount"],
            "savings_vs_budget": round(total_budget - prem_plan["total_budget"], 2),  # negative indicates premium expansion
            "description": "Upgrades dining to gourmet plated service, premium lighting and sound, and bespoke floral installations.",
        },
    }


def summarize_estimates(total_budget: float, estimates: dict[str, float]) -> dict:
    """Reconcile suggested estimates against a fixed budget without trusting model arithmetic."""
    if isinstance(total_budget, bool) or not isinstance(total_budget, (int, float)) or not math.isfinite(total_budget) or total_budget <= 0:
        raise ValueError("Budget must be a finite number greater than zero.")
    if not isinstance(estimates, dict) or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 for value in estimates.values()):
        raise ValueError("Estimates must be finite non-negative numbers.")
    total = round(sum(estimates.values()), 2)
    return {
        "categories": {key: round(value, 2) for key, value in estimates.items()},
        "total_budget": round(total_budget, 2),
        "estimated_total": total,
        "remaining": round(total_budget - total, 2),
        "utilization_percent": round(total / total_budget * 100, 1),
        "over_budget": total > total_budget,
    }


def compare_budget_matrix(
    initial_budget: float,
    recommended_categories: Dict[str, float],
    revised_categories: Optional[Dict[str, float]] = None,
    actual_quotations: Optional[Dict[str, float]] = None,
    currency: str = "₹",
) -> Dict[str, Any]:
    """Generate side-by-side comparison matrix: Initial/Recommended vs Revised vs Actual Quotations."""
    all_categories = sorted(list(set(
        list(recommended_categories.keys()) +
        list((revised_categories or {}).keys()) +
        list((actual_quotations or {}).keys())
    )))

    matrix = []
    total_rec = sum(recommended_categories.values())
    total_rev = sum((revised_categories or recommended_categories).values())
    total_act = sum((actual_quotations or {}).values())

    for cat in all_categories:
        rec_val = round(recommended_categories.get(cat, 0.0), 2)
        rev_val = round((revised_categories or {}).get(cat, rec_val), 2)
        act_val = round((actual_quotations or {}).get(cat, 0.0), 2)
        variance = round(act_val - rev_val, 2) if act_val > 0 else 0.0
        matrix.append({
            "category": cat,
            "recommended": rec_val,
            "revised": rev_val,
            "actual_quote": act_val if act_val > 0 else None,
            "variance": variance,
            "is_verified_quote": act_val > 0,
        })

    return {
        "initial_budget": round(initial_budget, 2),
        "recommended_total": round(total_rec, 2),
        "revised_total": round(total_rev, 2),
        "actual_total": round(total_act, 2) if total_act > 0 else None,
        "variance_total": round(total_act - total_rev, 2) if total_act > 0 else 0.0,
        "currency": currency,
        "rows": matrix,
    }
