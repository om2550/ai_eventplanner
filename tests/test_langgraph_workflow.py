"""Comprehensive automated tests for LangGraph Multi-Step AI Event Planning Workflow."""
import os
import shutil
import tempfile
from typing import Generator, Dict, Any
import pytest
from fastapi.testclient import TestClient
from langgraph.graph import StateGraph

from ai.workflow import build_event_planning_graph, event_planning_graph, run_event_planning_workflow
from ai.workflow.state import EventWorkflowState
from ai.workflow.graph import route_after_validation, route_after_analysis
from ai.schemas import EventPlanSchema
from rag.embeddings import DeterministicMockEmbeddings
from rag.config import EMBEDDING_DIMENSION
from rag.service import RagService
from backend.main import app

# Ensure tests run with offline testing flag
os.environ["TESTING"] = "1"


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------

@pytest.fixture
def temp_chroma_dir() -> Generator[str, None, None]:
    """Isolated temporary directory for ChromaDB storage during workflow tests."""
    temp_dir = tempfile.mkdtemp(prefix="test_wf_chroma_")
    yield temp_dir
    import gc
    gc.collect()
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_rag_service(temp_chroma_dir: str) -> RagService:
    """Instantiate a RagService backed by temporary Chroma storage and deterministic mock embeddings."""
    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    service = RagService(
        persist_directory=temp_chroma_dir,
        collection_name="test_wf_knowledge",
        embedding_function=mock_emb,
    )
    # Ingest a sample event planning doc into the temporary collection
    sample_content = (
        "For outdoor garden celebrations, always prioritize shaded seating structures, "
        "ambient fairy string lighting, and floral centerpieces using seasonal jasmine and marigolds. "
        "Recommend light Mediterranean buffets or artisanal grazing tables."
    )
    service.ingest_text(
        text=sample_content,
        title="garden celebration guide",
        category="decoration",
    )
    return service


@pytest.fixture
def valid_event_payload() -> Dict[str, Any]:
    """Valid standard event dictionary."""
    return {
        "name": "Maya's 30th Birthday",
        "type": "Birthday",
        "location": "Mumbai",
        "date": "2030-07-25",
        "guests": 60,
        "budget": 200000.0,
        "currency": "₹",
        "theme": "Tropical Sunset",
        "palette_preference": "Coral and Gold",
        "venue_type": "Outdoor Garden",
        "cuisine": "Continental and Asian",
        "dietary": "Vegetarian options required",
        "decoration_preferences": "Fairy lights, tropical florals",
        "entertainment_preferences": "Acoustic live band",
        "additional_instructions": "Focus on high-energy cake cutting at 8 PM.",
        "demo": True,
    }


# -----------------------------------------------------------------------------
# 1. Workflow Graph Structure Tests
# -----------------------------------------------------------------------------

def test_workflow_graph_compilation_and_topology():
    """Verify that the StateGraph builds and compiles with all required 8 nodes and error handler."""
    builder = build_event_planning_graph()
    assert isinstance(builder, StateGraph)

    # Verify all expected node identifiers are registered in the graph
    node_keys = set(builder.nodes.keys())
    expected_nodes = {
        "validate_input",
        "requirement_analysis",
        "rag_retrieval",
        "theme_and_palette",
        "venue_catering_decor",
        "schedule_and_checklist",
        "budget_calculation",
        "final_plan_assembly",
        "error_handler",
    }
    assert expected_nodes.issubset(node_keys), f"Missing nodes: {expected_nodes - node_keys}"

    # Verify compiled runnable object
    compiled = builder.compile()
    assert compiled is not None
    assert hasattr(compiled, "invoke")


# -----------------------------------------------------------------------------
# 2. Demo Mode Workflow Execution
# -----------------------------------------------------------------------------

def test_workflow_demo_mode_execution(valid_event_payload):
    """Run workflow with demo=True; verify complete plan generation with no external LLM calls."""
    plan = run_event_planning_workflow(valid_event_payload, use_rag=False)

    assert isinstance(plan, dict)
    assert plan["source"] == "demo"
    assert "theme" in plan and len(plan["theme"]) > 0
    assert "palette" in plan and len(plan["palette"]) >= 2
    assert "overview" in plan and len(plan["overview"]) >= 2
    assert "concept" in plan and len(plan["concept"]) >= 1
    assert "decoration" in plan and len(plan["decoration"]) >= 1
    assert "venue_guidance" in plan and len(plan["venue_guidance"]) >= 1
    assert "catering" in plan and len(plan["catering"]) >= 1
    assert "entertainment" in plan and len(plan["entertainment"]) >= 1
    assert "schedule" in plan and len(plan["schedule"]) >= 1
    assert "checklist" in plan and len(plan["checklist"]) >= 1
    assert "invitation" in plan and len(plan["invitation"]) > 0
    assert "cost_estimates" in plan and isinstance(plan["cost_estimates"], dict)
    assert "saving_tips" in plan and len(plan["saving_tips"]) >= 1


# -----------------------------------------------------------------------------
# 3. Conditional Routing Tests
# -----------------------------------------------------------------------------

def test_routing_validation_branch():
    """Verify conditional edge routing from validate_input to requirement_analysis or error_handler."""
    # Valid state -> routes to requirement_analysis
    valid_state: EventWorkflowState = {"is_valid": True, "validation_errors": []}
    assert route_after_validation(valid_state) == "requirement_analysis"

    # Invalid state -> routes to error_handler
    invalid_state: EventWorkflowState = {"is_valid": False, "validation_errors": ["Enter an event name."]}
    assert route_after_validation(invalid_state) == "error_handler"


def test_routing_rag_branch():
    """Verify conditional edge routing from requirement_analysis to rag_retrieval or theme_and_palette."""
    # use_rag=True -> routes to rag_retrieval
    rag_state: EventWorkflowState = {"use_rag": True}
    assert route_after_analysis(rag_state) == "rag_retrieval"

    # use_rag=False -> routes directly to theme_and_palette (skipping RAG)
    no_rag_state: EventWorkflowState = {"use_rag": False}
    assert route_after_analysis(no_rag_state) == "theme_and_palette"


def test_workflow_validation_failure_raises_value_error():
    """Verify that submitting invalid event parameters causes workflow to fail with a clear ValueError."""
    invalid_event = {
        "name": "",  # Missing name
        "type": "Party",
        "location": "Delhi",
        "date": "invalid-date",  # Invalid date format
        "guests": -10,  # Negative guest count
        "budget": 0,  # Zero budget
        "currency": "",
        "demo": True,
    }
    with pytest.raises(ValueError, match="Enter an event name|Choose a valid event date|Guest count must be at least 1"):
        run_event_planning_workflow(invalid_event)


# -----------------------------------------------------------------------------
# 4. RAG Integration in Workflow
# -----------------------------------------------------------------------------

def test_workflow_rag_retrieval_with_mock_service(valid_event_payload, mock_rag_service):
    """Verify that when mock RAG service contains documents, workflow retrieves context and sets grounded flag."""
    plan = run_event_planning_workflow(
        valid_event_payload,
        use_rag=True,
        rag_service=mock_rag_service,
    )
    assert plan["source"] == "demo"
    # Document was ingested with filename garden_celebration_guide.txt
    assert plan["grounded_with_rag"] is True
    assert any("garden_celebration_guide.txt" in s for s in plan.get("rag_sources", []))


def test_workflow_rag_disabled_bypasses_retrieval(valid_event_payload, mock_rag_service):
    """Verify that use_rag=False skips retrieval and sets grounded_with_rag=False."""
    plan = run_event_planning_workflow(
        valid_event_payload,
        use_rag=False,
        rag_service=mock_rag_service,
    )
    assert plan["grounded_with_rag"] is False
    assert plan.get("rag_sources") == []


def test_workflow_empty_rag_graceful_fallback(valid_event_payload, temp_chroma_dir):
    """Verify that an empty vectorstore collection handles retrieval gracefully without crashing."""
    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    empty_service = RagService(
        persist_directory=temp_chroma_dir,
        collection_name="test_wf_empty_knowledge",
        embedding_function=mock_emb,
    )
    plan = run_event_planning_workflow(
        valid_event_payload,
        use_rag=True,
        rag_service=empty_service,
    )
    assert plan["grounded_with_rag"] is False
    assert plan.get("rag_sources") == []


# -----------------------------------------------------------------------------
# 5. Deterministic Budget Arithmetic in Workflow
# -----------------------------------------------------------------------------

def test_workflow_budget_arithmetic_integrity(valid_event_payload):
    """Verify that workflow executes deterministic Python arithmetic and enforces budget invariants."""
    plan = run_event_planning_workflow(valid_event_payload, use_rag=False)
    estimates = plan["cost_estimates"]
    assert isinstance(estimates, dict)
    assert len(estimates) > 0

    total_budget = valid_event_payload["budget"]
    sum_estimates = sum(float(v) for v in estimates.values())

    # In demo mode, calculate_budget allocates exactly total_budget across categories
    assert round(sum_estimates, 2) <= total_budget + 1.0  # within rounding tolerance


# -----------------------------------------------------------------------------
# 6. Pydantic Schema Output Compliance
# -----------------------------------------------------------------------------

def test_workflow_output_validates_against_pydantic_schema(valid_event_payload):
    """Verify that the workflow dictionary strictly parses into EventPlanSchema."""
    plan = run_event_planning_workflow(valid_event_payload, use_rag=False)

    # Validates without exception against the Phase 4 Pydantic schema
    validated = EventPlanSchema(**plan)
    assert validated.theme == plan["theme"]
    assert len(validated.palette) >= 2
    for color in validated.palette:
        assert color.hex.startswith("#")
        assert len(color.hex) == 7


# -----------------------------------------------------------------------------
# 7. Mock LLM Execution for Live Path
# -----------------------------------------------------------------------------

def test_workflow_mock_llm_live_execution(valid_event_payload, monkeypatch):
    """Verify live workflow execution path using a mocked ChatGoogleGenerativeAI runnable."""
    import ai.workflow.nodes as nodes_module
    import re

    # Configure event as live
    live_event = dict(valid_event_payload)
    live_event["demo"] = False
    monkeypatch.setattr(nodes_module, "GEMINI_API_KEY", "mock-live-key")

    mock_schema_plan = EventPlanSchema(
        overview=["A custom live wedding gala in Mumbai."],
        theme="Royal Emerald Celebration",
        concept=["Opulent styling with emerald drape accents."],
        palette=[
            {"name": "Emerald Green", "hex": "#097969"},
            {"name": "Burnished Gold", "hex": "#D4AF37"},
        ],
        decoration=["Floral arch with white orchids and emerald velvet runners."],
        venue_guidance=["Ensure banquet hall has rigging points for chandeliers."],
        catering=["Five-course fusion banquet with bespoke dessert station."],
        entertainment=["Sufi fusion band followed by celebratory DJ set."],
        schedule=["6:30 PM — Red carpet arrival", "8:00 PM — Grand banquet entrance"],
        checklist=["Finalize banquet tasting", "Confirm sound engineering"],
        invitation="You are cordially invited to celebrate the Royal Emerald Celebration in Mumbai.",
        cost_estimates={"Venue": 80000.0, "Catering": 70000.0, "Decor": 50000.0},
        saving_tips=["Leverage in-house banquet audiovisual packages."],
    )

    class MockStructuredLLM:
        def __call__(self, inputs):
            return mock_schema_plan

        def invoke(self, inputs, *args, **kwargs):
            return mock_schema_plan

    class MockBaseLLM:
        def with_structured_output(self, schema):
            return MockStructuredLLM()

    monkeypatch.setattr(nodes_module, "get_gemini_llm", lambda model=None: MockBaseLLM())

    plan = run_event_planning_workflow(live_event, use_rag=False)
    assert plan["source"] == "live"
    assert plan["theme"] == "Royal Emerald Celebration"
    assert len(plan["palette"]) == 2
    assert plan["palette"][0]["hex"] == "#097969"
    assert plan["cost_estimates"]["Venue"] == 80000.0


# -----------------------------------------------------------------------------
# 8. FastAPI Endpoint Integration Tests
# -----------------------------------------------------------------------------

def test_fastapi_generate_endpoint_workflow_demo():
    """Verify POST /api/events/generate executes the LangGraph workflow in demo mode."""
    client = TestClient(app)
    payload = {
        "name": "Arjun's Graduation Party",
        "type": "Graduation",
        "location": "Bengaluru",
        "date": "2030-06-15",
        "guests": 45,
        "budget": 75000.0,
        "currency": "₹",
        "demo": True,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["source"] == "demo"
    assert "theme" in data
    assert len(data["palette"]) >= 2
    assert "cost_estimates" in data
    assert "remaining" not in data["cost_estimates"]  # cost_estimates is category dict


def test_fastapi_generate_endpoint_validation_error():
    """Verify POST /api/events/generate returns 422 on input validation failures."""
    client = TestClient(app)
    payload = {
        "name": "",  # Missing name
        "type": "Party",
        "location": "Delhi",
        "date": "invalid-date",
        "guests": -5,
        "budget": -100,
        "currency": "",
        "demo": True,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 422


def test_fastapi_generate_endpoint_missing_api_key_when_not_demo(monkeypatch):
    """Verify POST /api/events/generate returns 400 when demo=False and GEMINI_API_KEY is unset."""
    import backend.api.v1.endpoints.events as events_module
    monkeypatch.setattr(events_module, "GEMINI_API_KEY", "")

    client = TestClient(app)
    payload = {
        "name": "Tech Meetup",
        "type": "Corporate event",
        "location": "Hyderabad",
        "date": "2030-08-20",
        "guests": 100,
        "budget": 300000.0,
        "currency": "₹",
        "demo": False,
    }
    response = client.post("/api/events/generate", json=payload)
    assert response.status_code == 400
    assert "Gemini API key is not configured" in response.json()["detail"]
