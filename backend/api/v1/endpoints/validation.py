"""Validation endpoints wrapping existing deterministic validation logic."""
from fastapi import APIRouter
from backend.schemas.event import EventValidationRequest, EventValidationResponse
from utils.validators import validate_event

router = APIRouter()


@router.post("/validate", response_model=EventValidationResponse, summary="Validate event parameters")
def validate_event_endpoint(payload: EventValidationRequest):
    data = payload.model_dump()
    errors = validate_event(data)
    return EventValidationResponse(valid=len(errors) == 0, errors=errors)
