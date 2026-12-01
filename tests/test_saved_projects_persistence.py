"""Automated tests for Issue 1 (RAG Extracted Text Display) and Issue 2 (Saved Project Persistence)."""
import pytest
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.session import Base, init_db
from database.models import EventModel, EventPlanModel, BudgetAllocationModel, ChecklistItemModel
from database import crud
from rag.service import RagService


@pytest.fixture
def test_db():
    """Create an isolated in-memory SQLite database for testing persistence."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_complete_plan_persistence_and_schema_columns(test_db):
    """Test saving complete event plan with RAG provenance and raw output data."""
    # 1. Create base event
    event = crud.create_event(test_db, {
        "name": "Global Tech Summit 2026",
        "type": "Conference",
        "location": "Bengaluru Convention Center",
        "date": "2026-12-15",
        "guests": 250,
        "budget": 500000.0,
        "currency": "₹",
        "budget_tier": "premium",
        "duration_hours": 8.0,
    })
    assert event.id is not None

    # 2. Complete plan with structured outputs and RAG provenance
    plan_payload = {
        "theme": "Synergy in Innovation",
        "concept": ["Future of Agentic AI", "Real-time Edge Intelligence"],
        "palette": [{"name": "Emerald Green", "hex": "#10B981"}, {"name": "Slate Navy", "hex": "#1E293B"}],
        "overview": ["High-impact enterprise conference connecting developers and researchers."],
        "decoration": ["Branded minimalist keynote stages", "Interactive kiosk lighting"],
        "venue_guidance": ["Main plenary auditorium with breakout halls"],
        "catering": ["Continental breakfast", "Executive buffet luncheon", "Evening mocktails"],
        "entertainment": ["Keynote address", "Panel discussion", "Live AI demo booth"],
        "schedule": ["09:00 - Registration", "10:00 - Keynote", "13:00 - Lunch", "17:00 - Networking"],
        "checklist": ["Book auditorium", "Confirm AV technician", "Finalize catering headcount"],
        "invitation": "You are cordially invited to the Global Tech Summit 2026.",
        "cost_estimates": {"venue": 150000.0, "catering": 200000.0, "decor": 75000.0, "contingency": 75000.0},
        "saving_tips": ["Book venue during off-peak weekday"],
        "source": "live",
        "grounded_with_rag": True,
        "rag_sources": ["catering_and_menu_guide.txt", "venue_selection_guide.txt"],
        "retrieved_chunks": [
            {"doc_id": "catering_and_menu_guide", "content": "Executive Buffet: $45/person...", "score": 0.88}
        ],
        "detailed_schedule": [{"time": "09:00", "title": "Registration", "activity": "Badge pickup"}],
        "detailed_catering": {"packages": ["Executive"], "dietary": ["Gluten-free", "Vegan"]},
        "scenarios": {"conservative": 450000.0, "moderate": 500000.0, "optimistic": 550000.0},
    }

    saved_plan = crud.create_plan(test_db, event.id, plan_payload)
    assert saved_plan.id is not None
    assert saved_plan.event_id == event.id
    assert saved_plan.theme == "Synergy in Innovation"
    assert saved_plan.grounded_with_rag is True
    assert "catering_and_menu_guide.txt" in saved_plan.rag_sources
    assert len(saved_plan.retrieved_chunks) == 1
    assert saved_plan.raw_plan_data["theme"] == "Synergy in Innovation"
    assert saved_plan.detailed_schedule[0]["title"] == "Registration"


def test_idempotent_plan_saving_prevents_duplicate_records(test_db):
    """Ensure clicking 'Save Project' multiple times updates the existing plan row rather than inserting duplicates."""
    event = crud.create_event(test_db, {
        "name": "Annual Gala Dinner",
        "type": "Gala",
        "location": "Grand Ballroom",
        "date": "2026-11-30",
        "guests": 100,
        "budget": 200000.0,
    })

    initial_plan_data = {
        "theme": "Starlight Elegance",
        "overview": ["Initial draft overview."],
        "checklist": ["Draft guest list"],
        "cost_estimates": {"catering": 100000.0},
    }

    # First save
    plan1 = crud.create_plan(test_db, event.id, initial_plan_data)
    plan_id1 = plan1.id

    # Check total plans for this event
    plans = crud.get_plans_by_event(test_db, event.id)
    assert len(plans) == 1

    # Second save (e.g. user refined the plan or clicked Save Project again)
    refined_plan_data = {
        "theme": "Starlight Elegance & Crystal",
        "overview": ["Refined overview with VIP protocol."],
        "checklist": ["Draft guest list", "Order crystal centerpieces"],
        "cost_estimates": {"catering": 110000.0},
    }
    plan2 = crud.create_plan(test_db, event.id, refined_plan_data)

    # Must update the existing plan ID rather than creating a second record
    assert plan2.id == plan_id1
    plans_after = crud.get_plans_by_event(test_db, event.id)
    assert len(plans_after) == 1
    assert plans_after[0].theme == "Starlight Elegance & Crystal"
    assert len(plans_after[0].checklist) == 2


def test_idempotent_budget_saving_prevents_duplicate_records(test_db):
    """Ensure budget records update in-place without duplicate allocations."""
    event = crud.create_event(test_db, {
        "name": "Product Launch",
        "type": "Corporate",
        "location": "Auditorium A",
        "date": "2026-12-01",
        "guests": 80,
        "budget": 150000.0,
    })

    budget1_data = {
        "planned_budget": 150000.0,
        "estimated_total": 140000.0,
        "remaining": 10000.0,
        "utilization_percent": 93.3,
        "categories": {"venue": 50000.0, "catering": 50000.0, "decor": 40000.0},
    }
    b1 = crud.create_budget_record(test_db, event.id, budget1_data)
    b_id1 = b1.id

    budgets = crud.get_budgets_by_event(test_db, event.id)
    assert len(budgets) == 1

    # Save again with updated estimates
    budget2_data = {
        "planned_budget": 150000.0,
        "estimated_total": 145000.0,
        "remaining": 5000.0,
        "utilization_percent": 96.7,
        "categories": {"venue": 55000.0, "catering": 50000.0, "decor": 40000.0},
    }
    b2 = crud.create_budget_record(test_db, event.id, budget2_data)
    assert b2.id == b_id1

    budgets_after = crud.get_budgets_by_event(test_db, event.id)
    assert len(budgets_after) == 1
    assert budgets_after[0].remaining == 5000.0


def test_event_plan_retrieval_contains_full_stored_output(test_db):
    """Ensure get_event() returns complete output without calling external APIs."""
    event = crud.create_event(test_db, {
        "name": "Retreat 2026",
        "type": "Corporate Retreat",
        "location": "Hilltop Resort",
        "date": "2026-10-10",
        "guests": 40,
        "budget": 300000.0,
    })

    crud.create_plan(test_db, event.id, {
        "theme": "Nature & Strategy",
        "concept": ["Outdoor team building", "Strategic retreat"],
        "palette": [{"name": "Forest Green", "hex": "#2D5A27"}],
        "overview": ["3-day strategic leadership retreat."],
        "catering": ["Farm-to-table organic meals"],
        "schedule": ["Day 1: Arrival & Keynote", "Day 2: Strategy Sessions"],
        "checklist": ["Confirm resort booking", "Organize bus transport"],
        "invitation": "Join us for the 2026 Leadership Retreat.",
        "cost_estimates": {"venue": 150000.0, "catering": 100000.0},
        "saving_tips": ["Midweek group discount"],
        "grounded_with_rag": True,
        "rag_sources": ["venue_selection_guide.txt"],
        "retrieved_chunks": [{"doc_id": "venue_doc", "content": "Resort guidelines...", "score": 0.91}],
    })

    # Retrieve event with relationships
    loaded_event = crud.get_event(test_db, event.id)
    assert loaded_event is not None
    assert len(loaded_event.plans) == 1
    p = loaded_event.plans[0]
    assert p.theme == "Nature & Strategy"
    assert p.grounded_with_rag is True
    assert p.rag_sources == ["venue_selection_guide.txt"]
    assert p.raw_plan_data["theme"] == "Nature & Strategy"


def test_rag_verbatim_document_content_retrieval():
    """Verify that get_document_content() returns complete extracted text containing packages, pricing, and menus."""
    rag = RagService()
    # Check for known seeded document
    doc_id = "catering_and_menu_guide_7f10cc43341df83d"
    content_data = rag.get_document_content(doc_id)
    if not content_data:
        # Fallback to search any catering document
        docs = rag.list_documents()
        catering_docs = [d for d in docs if "catering" in d.get("filename", "").lower() or "catering" in d.get("doc_id", "").lower()]
        if catering_docs:
            doc_id = catering_docs[0]["doc_id"]
            content_data = rag.get_document_content(doc_id)

    assert content_data is not None
    extracted_text = content_data.get("extracted_text", "")
    assert len(extracted_text) > 100
    # Must contain menu or package details from the knowledge base
    lower_text = extracted_text.lower()
    assert any(keyword in lower_text for keyword in ["package", "menu", "catering", "dietary", "option", "pricing", "cost"])
