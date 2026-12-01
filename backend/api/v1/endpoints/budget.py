"""Budget endpoints wrapping existing deterministic budget module."""
from fastapi import APIRouter, HTTPException
from backend.schemas.budget import (
    BudgetCalculateRequest, BudgetSummarizeRequest, BudgetResponse,
    BudgetAdvancedRequest, BudgetScenariosRequest, BudgetCompareRequest
)
from utils.budget import (
    calculate_budget, summarize_estimates,
    calculate_budget_advanced, generate_budget_scenarios, compare_budget_matrix
)

router = APIRouter()


@router.post("/budget/calculate", response_model=BudgetResponse, summary="Calculate deterministic category allocation")
def calculate_budget_endpoint(payload: BudgetCalculateRequest):
    try:
        result = calculate_budget(payload.total_budget, payload.allocations)
        return BudgetResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/budget/advanced", summary="Calculate advanced budget with priorities and cost per guest")
def calculate_advanced_budget_endpoint(payload: BudgetAdvancedRequest):
    try:
        return calculate_budget_advanced(
            total_budget=payload.total_budget,
            guests=payload.guests,
            event_type=payload.event_type,
            priorities=payload.priorities,
            custom_allocations=payload.custom_allocations,
            currency=payload.currency,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/budget/scenarios", summary="Generate Economical, Balanced, and Premium deterministic budget scenarios")
def generate_scenarios_endpoint(payload: BudgetScenariosRequest):
    try:
        return generate_budget_scenarios(
            total_budget=payload.total_budget,
            guests=payload.guests,
            event_type=payload.event_type,
            priorities=payload.priorities,
            currency=payload.currency,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/budget/compare", summary="Compare initial, recommended, revised, and actual quotations")
def compare_budget_endpoint(payload: BudgetCompareRequest):
    try:
        return compare_budget_matrix(
            initial_budget=payload.initial_budget,
            recommended_categories=payload.recommended_categories,
            revised_categories=payload.revised_categories,
            actual_quotations=payload.actual_quotations,
            currency=payload.currency,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/budget/summarize", response_model=BudgetResponse, summary="Summarize and reconcile suggested estimates")
def summarize_estimates_endpoint(payload: BudgetSummarizeRequest):
    try:
        result = summarize_estimates(payload.total_budget, payload.estimates)
        return BudgetResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
