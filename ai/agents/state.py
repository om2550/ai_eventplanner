"""Typed state definition for LangGraph multi-agent event planning workflow."""
from typing import TypedDict, List, Dict, Any, Optional


class MultiAgentEventState(TypedDict, total=False):
    """Unified typed state transferred between Supervisor and Worker agents in LangGraph."""

    # 1. User Event Input & Configuration
    event_input: Dict[str, Any]
    use_rag: bool
    model: Optional[str]
    rag_service: Optional[Any]

    # 2. Input Validation Status
    is_valid: bool
    validation_errors: List[str]
    error_message: Optional[str]

    # 3. Supervisor Task Delegation
    supervisor_plan: Optional[Dict[str, Any]]

    # 4. Worker Agent Outputs
    theme_output: Optional[Dict[str, Any]]
    venue_output: Optional[Dict[str, Any]]
    catering_output: Optional[Dict[str, Any]]
    budget_output: Optional[Dict[str, Any]]
    schedule_output: Optional[Dict[str, Any]]

    # 5. Supervisor Review & Revision Loop Tracking
    supervisor_review: Optional[Dict[str, Any]]
    revision_count: int
    max_revisions: int
    revising_agents: List[str]
    active_agent: Optional[str]

    # 6. Audit Logging & Status Tracking
    agent_logs: List[Dict[str, Any]]

    # 7. Final Consolidated Output (Matches EventPlanSchema)
    final_plan: Optional[Dict[str, Any]]
