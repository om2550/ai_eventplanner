"""FastAPI endpoints for Event Checklists and Task Management (Phase 10)."""
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, status
from sqlalchemy.orm import Session

from backend.api.deps import get_db, get_optional_current_user
from database.models import UserModel
from database import crud
from backend.schemas.checklist import (
    ChecklistItemCreate, ChecklistItemUpdate, ChecklistItemResponse, ChecklistSummaryResponse
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Checklists"])


def _verify_event_access(db: Session, event_id: str, current_user: Optional[UserModel]):
    """Ensure user has permission to access this event's checklists."""
    event = crud.get_event(db, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Event '{event_id}' not found.")
    if event.user_id is not None:
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to access this event's checklist.",
            )
        if event.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to access this checklist.",
            )
    elif current_user is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Authenticated users cannot access unassigned guest event checklists.",
        )
    return event


@router.get("/events/{event_id}/checklists", response_model=ChecklistSummaryResponse, summary="Get event checklist tasks and completion metrics")
def get_event_checklists(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[UserModel] = Depends(get_optional_current_user),
):
    _verify_event_access(db, event_id, current_user)
    items = crud.get_checklist_items(db, event_id)

    total = len(items)
    completed = sum(1 for it in items if it.status.lower() == "completed")
    in_progress = sum(1 for it in items if it.status.lower() == "in progress")
    pending = total - completed - in_progress
    pct = round((completed / total * 100.0), 1) if total > 0 else 0.0

    return ChecklistSummaryResponse(
        total_tasks=total,
        completed_tasks=completed,
        in_progress_tasks=in_progress,
        pending_tasks=pending,
        completion_percentage=pct,
        items=[ChecklistItemResponse.model_validate(it) for it in items],
    )


@router.post("/events/{event_id}/checklists", response_model=ChecklistItemResponse, status_code=status.HTTP_201_CREATED, summary="Create a new checklist task")
def add_checklist_item(
    event_id: str,
    payload: ChecklistItemCreate,
    db: Session = Depends(get_db),
    current_user: Optional[UserModel] = Depends(get_optional_current_user),
):
    _verify_event_access(db, event_id, current_user)
    item = crud.create_checklist_item(db, event_id, payload.model_dump())
    return ChecklistItemResponse.model_validate(item)


@router.patch("/events/{event_id}/checklists/{item_id}", response_model=ChecklistItemResponse, summary="Update checklist task status, priority, or deadline")
def update_checklist_item(
    event_id: str,
    item_id: str,
    payload: ChecklistItemUpdate,
    db: Session = Depends(get_db),
    current_user: Optional[UserModel] = Depends(get_optional_current_user),
):
    _verify_event_access(db, event_id, current_user)
    updated = crud.update_checklist_item(db, item_id, payload.model_dump(exclude_unset=True), event_id=event_id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Checklist item '{item_id}' not found.")
    return ChecklistItemResponse.model_validate(updated)


@router.delete("/events/{event_id}/checklists/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a checklist task")
def delete_checklist_item(
    event_id: str,
    item_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[UserModel] = Depends(get_optional_current_user),
):
    _verify_event_access(db, event_id, current_user)
    deleted = crud.delete_checklist_item(db, item_id, event_id=event_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Checklist item '{item_id}' not found.")
    return None
