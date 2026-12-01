"""Comprehensive tests for the Supervisor-Worker Multi-Agent AI Event Planning System."""
import pytest
import os
from starlette.testclient import TestClient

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
from ai.workflow.multi_agent_graph import (
    run_multi_agent_workflow,
    build_multi_agent_graph,
    route_after_supervisor_review,
)
from backend.main import app
from utils.pdf_generator import create_event_pdf
from database.session import get_db
from database import crud

os.environ["TESTING"] = "1"


@pytest.fixture
def sample_event():
    return {
        "name": "Arjun & Sneha Wedding Gala",
        "type": "Wedding",
        "location": "Jaipur, Rajasthan",
        "date": "2030-11-20",
        "guests": 150,
        "budget": 500000.0,
        "currency": "₹",
        "theme": "Royal Rajasthani Heritage",
        "palette_preference": "Marigold Gold and Deep Crimson",
        "venue_type": "Heritage Palace Lawn",
        "cuisine": "Royal Marwari & North Indian",
        "dietary": "Strict vegetarian and dedicated Jain options",
        "demo": True,
    }


# -----------------------------------------------------------------------------
# 1. Independent Agent Execution Tests
# -----------------------------------------------------------------------------

def test_supervisor_agent_task_planning(sample_event):
    """Test Event Supervisor Agent task breakdown and delegation."""
    plan: SupervisorTaskPlan = EventSupervisorAgent.plan_and_delegate(sample_event)
    assert isinstance(plan, SupervisorTaskPlan)
    assert "theme_agent" in plan.assigned_tasks
    assert "venue_agent" in plan.assigned_tasks
    assert "catering_agent" in plan.assigned_tasks
    assert "budget_agent" in plan.assigned_tasks
    assert "schedule_agent" in plan.assigned_tasks
    assert plan.market_tier in ("Metro", "Tier-2", "Regional")
    assert len(plan.key_constraints) >= 1


def test_theme_agent_independent_execution(sample_event):
    """Test Theme and Decoration Agent output structure and palette."""
    output: ThemeAgentOutput = run_theme_agent(sample_event, supervisor_assignment="Design Rajasthani decor")
    assert isinstance(output, ThemeAgentOutput)
    assert len(output.theme) > 0
    assert len(output.concept) >= 4
    assert len(output.palette) >= 3
    assert all(c.hex.startswith("#") and len(c.hex) == 7 for c in output.palette)
    assert len(output.decoration) >= 6
    assert output.decor_cost_estimate > 0


def test_venue_agent_independent_execution(sample_event):
    """Test Venue and Destination Agent spatial requirements and guidance."""
    output: VenueAgentOutput = run_venue_agent(sample_event, supervisor_assignment="Check palace lawns")
    assert isinstance(output, VenueAgentOutput)
    assert output.space_requirements_sqft >= 1500
    assert len(output.venue_guidance) >= 4
    assert output.venue_cost_estimate > 0


def test_catering_agent_independent_execution(sample_event):
    """Test Catering and Hospitality Agent service style and culinary courses."""
    output: CateringAgentOutput = run_catering_agent(sample_event, supervisor_assignment="Design royal feast")
    assert isinstance(output, CateringAgentOutput)
    assert len(output.service_style) > 0
    assert len(output.catering) >= 6
    assert output.estimated_per_person_rate > 0
    assert output.catering_cost_estimate > 0


def test_budget_agent_numerical_authority(sample_event):
    """Test Budget Management Agent enforces strict Python numerical authority."""
    theme_out = run_theme_agent(sample_event)
    venue_out = run_venue_agent(sample_event)
    cat_out = run_catering_agent(sample_event)

    budget_out: BudgetAgentOutput = run_budget_agent(
        sample_event,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=cat_out,
    )
    assert isinstance(budget_out, BudgetAgentOutput)
    # The sum of all allocated categories must equal exactly the user's budget ceiling
    assert budget_out.total_allocated == pytest.approx(sample_event["budget"], rel=1e-2)
    assert "Venue" in budget_out.cost_estimates
    assert "Catering" in budget_out.cost_estimates
    assert "Decoration" in budget_out.cost_estimates
    assert len(budget_out.saving_tips) >= 3


def test_schedule_agent_independent_execution(sample_event):
    """Test Schedule and Timeline Agent milestones, checklists, and invitations."""
    theme_out = run_theme_agent(sample_event)
    venue_out = run_venue_agent(sample_event)
    cat_out = run_catering_agent(sample_event)

    sched_out: ScheduleAgentOutput = run_schedule_agent(
        sample_event,
        theme_output=theme_out,
        venue_output=venue_out,
        catering_output=cat_out,
    )
    assert isinstance(sched_out, ScheduleAgentOutput)
    assert len(sched_out.schedule) >= 6
    assert len(sched_out.checklist) >= 8
    assert len(sched_out.invitation) > 20


# -----------------------------------------------------------------------------
# 2. Supervisor Review and Revision Loop Tests
# -----------------------------------------------------------------------------

def test_supervisor_review_budget_compliance(sample_event):
    """Test Supervisor Agent approves proposals when within budget."""
    theme_out = run_theme_agent(sample_event)
    venue_out = run_venue_agent(sample_event)
    cat_out = run_catering_agent(sample_event)
    budget_out = run_budget_agent(sample_event, theme_out, venue_out, cat_out)

    review: SupervisorReviewOutput = EventSupervisorAgent.review_and_evaluate(
        sample_event, theme_out, venue_out, cat_out, budget_out, revision_count=0, max_revisions=2
    )
    assert isinstance(review, SupervisorReviewOutput)
    assert review.approved is True
    assert len(review.revision_targets) == 0


def test_supervisor_review_budget_exceeded_revision_trigger(sample_event):
    """Test Supervisor Agent requests revisions when budget is exceeded."""
    theme_out = run_theme_agent(sample_event)
    venue_out = run_venue_agent(sample_event)
    cat_out = run_catering_agent(sample_event)

    # Simulate an artificial budget overrun
    fake_budget_out = BudgetAgentOutput(
        cost_estimates={"Venue": 250000.0, "Catering": 300000.0, "Decoration": 150000.0},
        total_allocated=700000.0,
        budget_limit=500000.0,
        variance=-200000.0,
        is_within_budget=False,
        saving_tips=["Cut decor"],
    )

    review: SupervisorReviewOutput = EventSupervisorAgent.review_and_evaluate(
        sample_event, theme_out, venue_out, cat_out, fake_budget_out, revision_count=0, max_revisions=2
    )
    assert review.approved is False
    assert len(review.revision_targets) >= 1
    assert "catering_agent" in review.revision_targets or "theme_agent" in review.revision_targets
    assert len(review.feedback_instructions) >= 1


def test_routing_after_supervisor_review():
    """Verify conditional edge routes to revision when unapproved, and schedule when approved."""
    state_unapproved = {
        "supervisor_review": {"approved": False, "revision_targets": ["catering_agent"]},
        "revision_count": 0,
        "max_revisions": 2,
    }
    assert route_after_supervisor_review(state_unapproved) == "worker_revision"

    state_max_revisions = {
        "supervisor_review": {"approved": False, "revision_targets": ["catering_agent"]},
        "revision_count": 2,
        "max_revisions": 2,
    }
    assert route_after_supervisor_review(state_max_revisions) == "schedule_worker"

    state_approved = {
        "supervisor_review": {"approved": True, "revision_targets": []},
        "revision_count": 0,
        "max_revisions": 2,
    }
    assert route_after_supervisor_review(state_approved) == "schedule_worker"


# -----------------------------------------------------------------------------
# 3. End-to-End Multi-Agent Workflow Execution Tests
# -----------------------------------------------------------------------------

def test_multi_agent_workflow_execution_demo(sample_event):
    """Test complete multi-agent workflow executes and returns consolidated plan with agent outputs."""
    plan = run_multi_agent_workflow(sample_event)
    assert plan is not None
    assert plan.get("source") == "demo"
    assert "agent_outputs" in plan
    agents = plan["agent_outputs"]
    assert "supervisor_plan" in agents
    assert "theme_agent" in agents
    assert "venue_agent" in agents
    assert "catering_agent" in agents
    assert "budget_agent" in agents
    assert "schedule_agent" in agents

    # Verify 15 target output sections
    assert len(plan["overview"]) >= 6
    assert len(plan["concept"]) >= 4
    assert len(plan["palette"]) >= 3
    assert len(plan["decoration"]) >= 6
    assert len(plan["venue_guidance"]) >= 4
    assert len(plan["catering"]) >= 6
    assert len(plan["entertainment"]) >= 4
    assert len(plan["schedule"]) >= 6
    assert len(plan["checklist"]) >= 8
    assert len(plan["invitation"]) > 20
    assert sum(plan["cost_estimates"].values()) == pytest.approx(sample_event["budget"], rel=1e-2)


def test_fastapi_generate_endpoint_returns_agent_outputs(sample_event):
    """Test FastAPI /events/generate returns multi-agent plan with agent_outputs."""
    client = TestClient(app)
    response = client.post("/api/v1/events/generate", json=sample_event)
    assert response.status_code == 200
    data = response.json()
    assert "theme" in data
    assert "agent_outputs" in data
    assert data["agent_outputs"]["supervisor_plan"] is not None
    assert data["agent_outputs"]["theme_agent"] is not None


def test_multi_agent_plan_persists_to_sqlite(sample_event):
    """Test that SQLite database persists multi-agent plan verbatim."""
    db = next(get_db())
    evt = crud.create_event(db, sample_event, user_id=None)
    plan = run_multi_agent_workflow(sample_event)
    saved_plan = crud.create_plan(db, evt.id, plan)
    assert saved_plan.id is not None
    assert saved_plan.theme == plan["theme"]

    # Retrieve by plan ID and by event ID and verify
    reloaded = crud.get_plan(db, saved_plan.id)
    assert reloaded is not None
    assert reloaded.theme == plan["theme"]
    assert len(reloaded.overview) == len(plan["overview"])


def test_multi_agent_pdf_generation(sample_event):
    """Test that PDF generator formats multi-agent event plan cleanly."""
    from utils.budget import summarize_estimates
    plan = run_multi_agent_workflow(sample_event)
    b_summary = summarize_estimates(sample_event["budget"], plan["cost_estimates"])
    pdf_bytes = create_event_pdf(sample_event, plan, b_summary)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 2000
    assert pdf_bytes.startswith(b"%PDF")
