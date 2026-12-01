"""PDF generation endpoint wrapping utils.pdf_generator."""
from typing import Dict, Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Response
from utils.pdf_generator import create_event_pdf

router = APIRouter()


class PDFGenerateRequest(BaseModel):
    event: Dict[str, Any] = Field(..., description="Event parameters")
    plan: Dict[str, Any] = Field(..., description="Event plan payload")
    budget: Dict[str, Any] = Field(..., description="Budget summary payload")


@router.post("/pdf/generate", summary="Generate event plan PDF")
@router.post("/export/pdf", summary="Generate event plan PDF (legacy route)")
def generate_pdf_endpoint(payload: PDFGenerateRequest):
    try:
        pdf_bytes = create_event_pdf(payload.event, payload.plan, payload.budget)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="event-plan.pdf"',
                "Content-Type": "application/pdf",
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to create PDF: {str(exc)}")
