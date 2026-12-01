"""Demo plan generation and authenticated plan retrieval/update/refinement endpoints."""
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_current_user
from backend.core.config import settings
from backend.core.rate_limit import rate_limit
from backend.schemas.event import EventBase
from backend.schemas.plan import EventPlanResponse, EventPlanInDB, EventPlanUpdate
from agents.demo_plan import build_demo_plan
from ai.workflow.refinement import refine_event_plan
from database import crud
from database.models import UserModel, EventPlanModel


class PlanRefineRequest(BaseModel):
    current_plan: Dict[str, Any]
    event: Dict[str, Any]
    instruction: str
    event_id: Optional[str] = None
    plan_id: Optional[str] = None


router = APIRouter()


def _enforce_event_ownership(db: Session, event_id: str, current_user: UserModel) -> None:
    """Verify event exists and belongs to the authenticated user."""
    event = crud.get_event(db, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Event '{event_id}' not found.")
    if event.user_id is None or event.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have permission to access this event's plan.",
        )


def _enforce_plan_ownership(db: Session, plan_id: str, current_user: UserModel) -> EventPlanModel:
    """Verify plan exists and its parent event belongs to the authenticated user."""
    plan = crud.get_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    event = crud.get_event(db, plan.event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    if event.user_id is None or event.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not have permission to access this plan.",
        )
    return plan


@router.post(
    "/plans/refine",
    summary="Refine specific components of an event plan based on user instruction",
    dependencies=[Depends(rate_limit("event_generation", lambda: settings.RATE_LIMIT_GENERATE_MAX))],
)
def refine_plan_endpoint(
    payload: PlanRefineRequest,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.plan_id:
        _enforce_plan_ownership(db, payload.plan_id, current_user)
    target_event_id = payload.event_id or (payload.event.get("id") if isinstance(payload.event, dict) else None)
    if target_event_id:
        _enforce_event_ownership(db, str(target_event_id), current_user)
    return refine_event_plan(payload.current_plan, payload.event, payload.instruction)


@router.post("/plans/demo", response_model=EventPlanResponse, summary="Generate deterministic demo event plan")
def generate_demo_plan_endpoint(payload: EventBase):
    raw_event = payload.to_event_dict()
    plan = build_demo_plan(raw_event)
    plan["source"] = "demo"
    return EventPlanResponse(**plan)


@router.get("/plans/{plan_id}", response_model=EventPlanInDB, summary="Retrieve a specific event plan by ID")
def get_plan_endpoint(
    plan_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _enforce_plan_ownership(db, plan_id, current_user)


@router.put("/plans/{plan_id}", response_model=EventPlanInDB, summary="Update editable fields of an event plan")
def update_plan_endpoint(
    plan_id: str,
    payload: EventPlanUpdate,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _enforce_plan_ownership(db, plan_id, current_user)
    updated = crud.update_plan(db, plan_id, payload.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return updated


@router.delete("/plans/{plan_id}", summary="Delete an event plan")
def delete_plan_endpoint(
    plan_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _enforce_plan_ownership(db, plan_id, current_user)
    deleted = crud.delete_plan(db, plan_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_id}' not found.")
    return {"status": "deleted", "id": plan_id}
