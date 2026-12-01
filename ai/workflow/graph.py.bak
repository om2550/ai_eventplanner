"""LangGraph workflow definition, compilation, and execution for AI Event Planner."""
import logging
from typing import Dict, Any, Optional, Literal
from langgraph.graph import StateGraph, START, END

from ai.workflow.state import EventWorkflowState
from ai.workflow.nodes import (
    validate_input_node,
    requirement_analysis_node,
    rag_retrieval_node,
    theme_and_palette_node,
    venue_catering_decor_node,
    schedule_and_checklist_node,
    budget_calculation_node,
    final_plan_assembly_node,
    error_handler_node,
)

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Conditional Routing Functions
# -----------------------------------------------------------------------------

def route_after_validation(state: EventWorkflowState) -> Literal["requirement_analysis", "error_handler"]:
    """Route to requirement analysis if input is valid; otherwise route to error handler."""
    if state.get("is_valid", True):
        return "requirement_analysis"
    logger.warning("Event validation failed; routing directly to error handler.")
    return "error_handler"


def route_after_analysis(state: EventWorkflowState) -> Literal["rag_retrieval", "theme_and_palette"]:
    """Route to RAG retrieval if use_rag is enabled; otherwise skip directly to theme and palette."""
    if state.get("use_rag", True):
        return "rag_retrieval"
    logger.info("use_rag=False; bypassing RAG retrieval node.")
    return "theme_and_palette"


# -----------------------------------------------------------------------------
# Graph Construction and Compilation
# -----------------------------------------------------------------------------

def build_event_planning_graph() -> StateGraph:
    """Build and configure the 8-step LangGraph event planning workflow."""
    workflow = StateGraph(EventWorkflowState)

    # 1. Register all nodes
    workflow.add_node("validate_input", validate_input_node)
    workflow.add_node("requirement_analysis", requirement_analysis_node)
    workflow.add_node("rag_retrieval", rag_retrieval_node)
    workflow.add_node("theme_and_palette", theme_and_palette_node)
    workflow.add_node("venue_catering_decor", venue_catering_decor_node)
    workflow.add_node("schedule_and_checklist", schedule_and_checklist_node)
    workflow.add_node("budget_calculation", budget_calculation_node)
    workflow.add_node("final_plan_assembly", final_plan_assembly_node)
    workflow.add_node("error_handler", error_handler_node)

    # 2. Add edges and conditional routing
    workflow.add_edge(START, "validate_input")

    workflow.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {
            "requirement_analysis": "requirement_analysis",
            "error_handler": "error_handler",
        },
    )

    workflow.add_conditional_edges(
        "requirement_analysis",
        route_after_analysis,
        {
            "rag_retrieval": "rag_retrieval",
            "theme_and_palette": "theme_and_palette",
        },
    )

    workflow.add_edge("rag_retrieval", "theme_and_palette")
    workflow.add_edge("theme_and_palette", "venue_catering_decor")
    workflow.add_edge("venue_catering_decor", "schedule_and_checklist")
    workflow.add_edge("schedule_and_checklist", "budget_calculation")
    workflow.add_edge("budget_calculation", "final_plan_assembly")

    workflow.add_edge("final_plan_assembly", END)
    workflow.add_edge("error_handler", END)

    return workflow


# Compile the singleton workflow runnable
event_planning_graph = build_event_planning_graph().compile()


# -----------------------------------------------------------------------------
# High-Level Orchestrator Function
# -----------------------------------------------------------------------------

def run_event_planning_workflow(
    event_data: Dict[str, Any],
    use_rag: bool = True,
    model: Optional[str] = None,
    rag_service: Optional[Any] = None,
) -> Dict[str, Any]:
    """Execute the compiled LangGraph workflow end-to-end for event planning.

    Args:
        event_data: Dictionary containing event inputs (name, type, guests, budget, location, preferences).
        use_rag: Whether to perform semantic retrieval from ChromaDB (defaults to True).
        model: Optional model identifier override.
        rag_service: Optional RAG service override (e.g. for testing with mock vectorstores).

    Returns:
        Structured plan dictionary matching EventPlanSchema.

    Raises:
        ValueError: If validation fails or workflow cannot produce a valid plan.
    """
    initial_state: EventWorkflowState = {
        "event_input": event_data,
        "use_rag": use_rag,
        "model": model,
        "rag_service": rag_service,
        "is_valid": True,
        "validation_errors": [],
        "analysis": {},
        "retrieval_queries": [],
        "retrieved_chunks": [],
        "rag_sources": [],
        "rag_context_text": "",
        "grounded_with_rag": False,
        "retry_count": 0,
    }

    final_state = event_planning_graph.invoke(initial_state)

    if not final_state.get("is_valid", True):
        error_msg = final_state.get("error_message") or "Event input validation failed."
        raise ValueError(error_msg)

    final_plan = final_state.get("final_plan")
    if not final_plan:
        raise ValueError(final_state.get("error_message") or "Workflow failed to assemble a final plan.")

    return final_plan
