"""LangGraph workflow state definition for multi-step AI event planning."""
from typing import TypedDict, List, Dict, Any, Optional


class EventWorkflowState(TypedDict, total=False):
    """Unified typed state transferred between LangGraph workflow nodes."""

    # 1. Input Requirements
    event_input: Dict[str, Any]
    use_rag: bool
    model: Optional[str]
    rag_service: Optional[Any]

    # 2. Validation Status
    is_valid: bool
    validation_errors: List[str]

    # 3. Requirement Analysis & RAG Queries
    analysis: Dict[str, Any]
    retrieval_queries: List[Dict[str, str]]

    # 4. RAG Retrieval Outputs
    retrieved_chunks: List[Dict[str, Any]]
    rag_sources: List[str]
    rag_context_text: str
    grounded_with_rag: bool

    # 5. Component Planning Outputs
    theme: str
    concept: List[str]
    palette: List[Dict[str, str]]
    venue_guidance: List[str]
    catering: List[str]
    decoration: List[str]
    entertainment: List[str]
    schedule: List[str]
    checklist: List[str]
    invitation: str

    # 6. Deterministic Budget Allocations
    cost_estimates: Dict[str, float]
    saving_tips: List[str]
    budget_summary: Dict[str, Any]

    # 7. Final Assembly & Lifecycle Tracking
    final_plan: Optional[Dict[str, Any]]
    error_message: Optional[str]
    retry_count: int
