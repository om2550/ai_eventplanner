"""LangGraph Multi-Agent Workflow: Supervisor-Worker coordination with parallel execution and budget feedback loops."""
import logging
from typing import Dict, Any, Optional, Literal, List
from langgraph.graph import StateGraph, START, END

from ai.agents.state import MultiAgentEventState
from ai.agents.schemas import (
    SupervisorTaskPlan,
    SupervisorReviewOutput,
    ThemeAgentOutput,
    VenueAgentOutput,
    CateringAgentOutput,
    BudgetAgentOutput,
    ScheduleAgentOutput,
)
from ai.agents.supervisor import EventSupervisorAgent
from ai.agents.theme_agent import run_theme_agent
from ai.agents.venue_agent import run_venue_agent
from ai.agents.catering_agent import run_catering_agent
from ai.agents.budget_agent import run_budget_agent
from ai.agents.schedule_agent import run_schedule_agent
from utils.validators import validate_event

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# Node Implementations
# -----------------------------------------------------------------------------

def validate_input_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Validate event parameters before engaging multi-agent orchestration."""
    event_input = state.get("event_input", {})
    errors = validate_event(event_input)
    is_valid = len(errors) == 0
    return {
        "is_valid": is_valid,
        "validation_errors": errors,
        "error_message": "; ".join(errors) if errors else None,
    }


def supervisor_planning_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Supervisor Agent decomposes brief and assigns targeted tasks to worker agents."""
    event_input = state.get("event_input", {})
    model = state.get("model")
    logger.info("Supervisor Agent initiating task planning and delegation...")

    plan: SupervisorTaskPlan = EventSupervisorAgent.plan_and_delegate(event_input, model=model)
    return {
        "supervisor_plan": plan.model_dump(),
        "active_agent": "supervisor",
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Supervisor Agent",
            "action": "Task Delegation",
            "market_tier": plan.market_tier,
            "status": "success",
        }],
    }


def theme_worker_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Theme and Decoration Agent executes aesthetic, color, and zone decor design."""
    event_input = state.get("event_input", {})
    supervisor_plan = state.get("supervisor_plan") or {}
    assignments = supervisor_plan.get("assigned_tasks", {})
    task = assignments.get("theme_agent", "Design theme, palette, and decoration zones.")
    use_rag = state.get("use_rag", True)
    rag_service = state.get("rag_service")
    model = state.get("model")

    logger.info("Theme & Decoration Agent running...")
    output: ThemeAgentOutput = run_theme_agent(
        event_data=event_input,
        supervisor_assignment=task,
        revision_feedback="",
        rag_service=rag_service,
        model=model,
        use_rag=use_rag,
    )

    return {
        "theme_output": output.model_dump(),
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Theme & Decoration Agent",
            "action": "Theme & Decor Synthesis",
            "theme": output.theme,
            "decor_spend": output.decor_cost_estimate,
            "status": "success",
        }],
    }


def venue_worker_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Venue and Destination Agent evaluates spatial needs and venue candidates."""
    event_input = state.get("event_input", {})
    supervisor_plan = state.get("supervisor_plan") or {}
    assignments = supervisor_plan.get("assigned_tasks", {})
    task = assignments.get("venue_agent", "Formulate space, acoustics, and parking criteria.")
    use_rag = state.get("use_rag", True)
    rag_service = state.get("rag_service")
    model = state.get("model")

    logger.info("Venue & Destination Agent running...")
    output: VenueAgentOutput = run_venue_agent(
        event_data=event_input,
        supervisor_assignment=task,
        revision_feedback="",
        rag_service=rag_service,
        model=model,
        use_rag=use_rag,
    )

    return {
        "venue_output": output.model_dump(),
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Venue & Destination Agent",
            "action": "Spatial Feasibility & Venue Selection",
            "venue_category": output.venue_category,
            "venue_spend": output.venue_cost_estimate,
            "status": "success",
        }],
    }


def catering_worker_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Catering and Hospitality Agent designs multi-course menu and dietary protocols."""
    event_input = state.get("event_input", {})
    supervisor_plan = state.get("supervisor_plan") or {}
    assignments = supervisor_plan.get("assigned_tasks", {})
    task = assignments.get("catering_agent", "Design multi-course culinary selections and allergen protocols.")
    use_rag = state.get("use_rag", True)
    rag_service = state.get("rag_service")
    model = state.get("model")

    logger.info("Catering & Hospitality Agent running...")
    output: CateringAgentOutput = run_catering_agent(
        event_data=event_input,
        supervisor_assignment=task,
        revision_feedback="",
        rag_service=rag_service,
        model=model,
        use_rag=use_rag,
    )

    return {
        "catering_output": output.model_dump(),
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Catering & Hospitality Agent",
            "action": "Culinary & Dietary Design",
            "service_style": output.service_style,
            "catering_spend": output.catering_cost_estimate,
            "status": "success",
        }],
    }


def budget_worker_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Budget Management Agent reconciles expenditures and evaluates compliance."""
    event_input = state.get("event_input", {})
    theme_dict = state.get("theme_output")
    venue_dict = state.get("venue_output")
    catering_dict = state.get("catering_output")
    supervisor_plan = state.get("supervisor_plan") or {}
    task = supervisor_plan.get("assigned_tasks", {}).get("budget_agent", "Analyze expenditures.")
    model = state.get("model")

    theme_out = ThemeAgentOutput(**theme_dict) if theme_dict else None
    venue_out = VenueAgentOutput(**venue_dict) if venue_dict else None
    catering_out = CateringAgentOutput(**catering_dict) if catering_dict else None

    logger.info("Budget Management Agent evaluating proposed expenditures...")
    output: BudgetAgentOutput = run_budget_agent(
        event_data=event_input,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=catering_out,
        supervisor_assignment=task,
        model=model,
    )

    return {
        "budget_output": output.model_dump(),
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Budget Management Agent",
            "action": "Financial Variance & Allocation",
            "total_allocated": output.total_allocated,
            "is_within_budget": output.is_within_budget,
            "status": "success",
        }],
    }


def supervisor_review_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Supervisor Agent reviews worker proposals and checks whether budget revision is required."""
    event_input = state.get("event_input", {})
    theme_out = ThemeAgentOutput(**state["theme_output"])
    venue_out = VenueAgentOutput(**state["venue_output"])
    catering_out = CateringAgentOutput(**state["catering_output"])
    budget_out = BudgetAgentOutput(**state["budget_output"])
    rev_count = state.get("revision_count", 0)
    max_rev = state.get("max_revisions", 2)
    model = state.get("model")

    logger.info("Supervisor Agent reviewing combined worker outputs (Revision %d/%d)...", rev_count, max_rev)
    review: SupervisorReviewOutput = EventSupervisorAgent.review_and_evaluate(
        event_data=event_input,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=catering_out,
        budget_output=budget_out,
        revision_count=rev_count,
        max_revisions=max_rev,
        model=model,
    )

    return {
        "supervisor_review": review.model_dump(),
        "revising_agents": review.revision_targets,
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Supervisor Agent",
            "action": "Review & Feasibility Assessment",
            "approved": review.approved,
            "revision_targets": review.revision_targets,
            "status": "success",
        }],
    }


def worker_revision_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Targeted worker agents revise recommendations based on Supervisor feedback instructions."""
    event_input = state.get("event_input", {})
    review_dict = state.get("supervisor_review") or {}
    review = SupervisorReviewOutput(**review_dict)
    feedback_dict = review.feedback_instructions
    rev_count = state.get("revision_count", 0) + 1
    use_rag = state.get("use_rag", True)
    rag_service = state.get("rag_service")
    model = state.get("model")

    logger.info("Worker Revision Cycle %d triggered for agents: %s", rev_count, review.revision_targets)
    updates: Dict[str, Any] = {"revision_count": rev_count}

    if "catering_agent" in review.revision_targets:
        fb = feedback_dict.get("catering_agent", "Optimize menu courses to reduce spend.")
        revised_cat = run_catering_agent(
            event_data=event_input,
            supervisor_assignment="Revise menu to align with budget reduction.",
            revision_feedback=fb,
            rag_service=rag_service,
            model=model,
            use_rag=use_rag,
        )
        updates["catering_output"] = revised_cat.model_dump()

    if "theme_agent" in review.revision_targets:
        fb = feedback_dict.get("theme_agent", "Scale back decor scope to reduce spend.")
        revised_theme = run_theme_agent(
            event_data=event_input,
            supervisor_assignment="Revise decor styling to align with budget reduction.",
            revision_feedback=fb,
            rag_service=rag_service,
            model=model,
            use_rag=use_rag,
        )
        updates["theme_output"] = revised_theme.model_dump()

    updates["agent_logs"] = (state.get("agent_logs") or []) + [{
        "agent": "Worker Revision",
        "action": f"Cycle {rev_count} Executed",
        "revised_agents": review.revision_targets,
        "status": "success",
    }]
    return updates


def schedule_worker_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Schedule and Timeline Agent constructs timeline, checklist, and invitations."""
    event_input = state.get("event_input", {})
    theme_out = ThemeAgentOutput(**state["theme_output"])
    venue_out = VenueAgentOutput(**state["venue_output"])
    catering_out = CateringAgentOutput(**state["catering_output"])
    supervisor_plan = state.get("supervisor_plan") or {}
    task = supervisor_plan.get("assigned_tasks", {}).get("schedule_agent", "Construct run of show and checklist.")
    model = state.get("model")

    logger.info("Schedule & Timeline Agent running...")
    output: ScheduleAgentOutput = run_schedule_agent(
        event_data=event_input,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=catering_out,
        supervisor_assignment=task,
        model=model,
    )

    return {
        "schedule_output": output.model_dump(),
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Schedule & Timeline Agent",
            "action": "Timeline & Checklist Synthesis",
            "milestone_count": len(output.schedule),
            "status": "success",
        }],
    }


def final_plan_synthesis_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Supervisor Agent synthesizes all approved worker outputs into the consolidated EventPlanSchema."""
    event_input = state.get("event_input", {})
    theme_out = ThemeAgentOutput(**state["theme_output"])
    venue_out = VenueAgentOutput(**state["venue_output"])
    catering_out = CateringAgentOutput(**state["catering_output"])
    budget_out = BudgetAgentOutput(**state["budget_output"])
    schedule_out = ScheduleAgentOutput(**state["schedule_output"])
    plan_dict = state.get("supervisor_plan")
    sup_plan = SupervisorTaskPlan(**plan_dict) if plan_dict else None

    logger.info("Supervisor Agent synthesizing final consolidated plan...")
    final_plan = EventSupervisorAgent.synthesize_final_plan(
        event_data=event_input,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=catering_out,
        budget_output=budget_out,
        schedule_output=schedule_out,
        supervisor_plan=sup_plan,
    )

    return {
        "final_plan": final_plan,
        "agent_logs": (state.get("agent_logs") or []) + [{
            "agent": "Supervisor Agent",
            "action": "Final Plan Synthesis",
            "status": "completed",
        }],
    }


def error_handler_node(state: MultiAgentEventState) -> Dict[str, Any]:
    """Capture validation errors gracefully."""
    return {
        "final_plan": None,
        "error_message": state.get("error_message") or "Event requirements validation failed.",
    }


# -----------------------------------------------------------------------------
# Conditional Routing Functions
# -----------------------------------------------------------------------------

def route_after_validation(state: MultiAgentEventState) -> Literal["supervisor_planning", "error_handler"]:
    if state.get("is_valid", True):
        return "supervisor_planning"
    return "error_handler"


def route_after_supervisor_review(
    state: MultiAgentEventState,
) -> Literal["worker_revision", "schedule_worker"]:
    """Conditional feedback loop: route to revision if budget exceeded and revisions remain; else advance to schedule."""
    review_dict = state.get("supervisor_review") or {}
    review = SupervisorReviewOutput(**review_dict)
    rev_count = state.get("revision_count", 0)
    max_rev = state.get("max_revisions", 2)

    if not review.approved and rev_count < max_rev:
        logger.info("Budget overrun detected; routing to worker_revision (Revision %d of %d)", rev_count + 1, max_rev)
        return "worker_revision"

    logger.info("Plan approved or max revisions reached; routing to schedule_worker.")
    return "schedule_worker"


# -----------------------------------------------------------------------------
# Multi-Agent Graph Builder
# -----------------------------------------------------------------------------

def build_multi_agent_graph() -> StateGraph:
    """Build the compiled Supervisor-Worker multi-agent StateGraph with feedback loops."""
    workflow = StateGraph(MultiAgentEventState)

    # 1. Register all specialized agent nodes
    workflow.add_node("validate_input", validate_input_node)
    workflow.add_node("supervisor_planning", supervisor_planning_node)
    workflow.add_node("theme_worker", theme_worker_node)
    workflow.add_node("venue_worker", venue_worker_node)
    workflow.add_node("catering_worker", catering_worker_node)
    workflow.add_node("budget_worker", budget_worker_node)
    workflow.add_node("supervisor_review", supervisor_review_node)
    workflow.add_node("worker_revision", worker_revision_node)
    workflow.add_node("schedule_worker", schedule_worker_node)
    workflow.add_node("final_plan_synthesis", final_plan_synthesis_node)
    workflow.add_node("error_handler", error_handler_node)

    # 2. Add edges & conditional routing
    workflow.add_edge(START, "validate_input")

    workflow.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {
            "supervisor_planning": "supervisor_planning",
            "error_handler": "error_handler",
        },
    )

    # Supervisor fans out to domain worker agents
    workflow.add_edge("supervisor_planning", "theme_worker")
    workflow.add_edge("theme_worker", "venue_worker")
    workflow.add_edge("venue_worker", "catering_worker")
    workflow.add_edge("catering_worker", "budget_worker")

    # Budget worker feeds into Supervisor review
    workflow.add_edge("budget_worker", "supervisor_review")

    # Supervisor review conditional branch: revision loop OR advance to schedule
    workflow.add_conditional_edges(
        "supervisor_review",
        route_after_supervisor_review,
        {
            "worker_revision": "worker_revision",
            "schedule_worker": "schedule_worker",
        },
    )

    # Worker revision loops back to budget evaluation
    workflow.add_edge("worker_revision", "budget_worker")

    # Schedule worker advances to final synthesis
    workflow.add_edge("schedule_worker", "final_plan_synthesis")

    workflow.add_edge("final_plan_synthesis", END)
    workflow.add_edge("error_handler", END)

    return workflow


# Compile the singleton multi-agent workflow runnable
multi_agent_event_graph = build_multi_agent_graph().compile()


def run_multi_agent_workflow(
    event_data: Dict[str, Any],
    use_rag: bool = True,
    model: Optional[str] = None,
    rag_service: Optional[Any] = None,
    max_revisions: int = 2,
) -> Dict[str, Any]:
    """Execute the multi-agent event planning workflow end-to-end."""
    initial_state: MultiAgentEventState = {
        "event_input": event_data,
        "use_rag": use_rag,
        "model": model,
        "rag_service": rag_service,
        "is_valid": True,
        "validation_errors": [],
        "revision_count": 0,
        "max_revisions": max_revisions,
        "agent_logs": [],
    }

    final_state = multi_agent_event_graph.invoke(initial_state)

    if not final_state.get("is_valid", True):
        error_msg = final_state.get("error_message") or "Event input validation failed."
        raise ValueError(error_msg)

    final_plan = final_state.get("final_plan")
    if not final_plan:
        raise ValueError(final_state.get("error_message") or "Multi-agent workflow failed to synthesize a final plan.")

    return final_plan
