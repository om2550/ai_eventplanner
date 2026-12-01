"""Comprehensive test suite for SQLite persistence and ChromaDB RAG retrieval fixes."""
import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.session import Base
from database.models import UserModel, EventModel, EventPlanModel, BudgetAllocationModel, ChecklistItemModel
from database import crud
from rag.retriever import search_knowledge_base, format_retrieved_context
from rag.service import default_rag_service
from ai.workflow import run_event_planning_workflow
from frontend.api_client import api_client


@pytest.fixture
def test_db():
    """In-memory SQLite database for isolated unit testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


# -----------------------------------------------------------------------------
# 1. SQLite Data Retrieval and Ownership Tests
# -----------------------------------------------------------------------------

def test_sqlite_user_and_guest_event_isolation(test_db):
    """Verify that users see their own events and legacy events, while guests only see unassigned events."""
    # Create two users
    u1 = crud.create_user(test_db, {
        "full_name": "Alice User",
        "email": "alice@test.com",
        "username": "alice",
        "hashed_password": "hashed_alice_pw"
    })
    u2 = crud.create_user(test_db, {
        "full_name": "Bob User",
        "email": "bob@test.com",
        "username": "bob",
        "hashed_password": "hashed_bob_pw"
    })

    # Create private events
    e1 = crud.create_event(test_db, {
        "name": "Alice Private Gala",
        "type": "Corporate",
        "location": "Mumbai",
        "date": "2026-12-01",
        "guests": 100,
        "budget": 200000.0,
    }, user_id=u1.id)

    e2 = crud.create_event(test_db, {
        "name": "Bob Private Summit",
        "type": "Conference",
        "location": "Bengaluru",
        "date": "2026-12-10",
        "guests": 50,
        "budget": 150000.0,
    }, user_id=u2.id)

    # Create unassigned legacy/demo event
    e_legacy = crud.create_event(test_db, {
        "name": "Public Demo Wedding",
        "type": "Wedding",
        "location": "Goa",
        "date": "2026-12-25",
        "guests": 200,
        "budget": 500000.0,
    }, user_id=None)

    # 1. Alice query: Should see Alice's event + legacy event (2 total), NEVER Bob's event
    alice_events = crud.get_events(test_db, user_id=u1.id, include_unassigned=True)
    alice_ids = [e.id for e in alice_events]
    assert e1.id in alice_ids
    assert e_legacy.id in alice_ids
    assert e2.id not in alice_ids
    assert crud.count_events(test_db, user_id=u1.id, include_unassigned=True) == 2

    # 2. Guest query: Should see ONLY unassigned legacy event (1 total), NEVER Alice's or Bob's
    guest_events = crud.get_events(test_db, user_id=None, include_unassigned=True)
    guest_ids = [e.id for e in guest_events]
    assert e_legacy.id in guest_ids
    assert e1.id not in guest_ids
    assert e2.id not in guest_ids
    assert crud.count_events(test_db, user_id=None, include_unassigned=True) == 1

    # 3. Direct fetch ownership filter
    assert crud.get_event(test_db, e1.id, user_id=u1.id) is not None
    assert crud.get_event(test_db, e2.id, user_id=u1.id, include_unassigned=False) is None
    assert crud.get_event(test_db, e_legacy.id, user_id=u1.id, include_unassigned=True) is not None


def test_sqlite_checklist_lifecycle(test_db):
    """Verify that checklists can be created, retrieved, updated, and persisted in SQLite."""
    event = crud.create_event(test_db, {
        "name": "Checklist Test Event",
        "type": "Birthday",
        "location": "Pune",
        "date": "2026-12-05",
        "guests": 40,
        "budget": 50000.0,
    })

    # Create checklist tasks
    t1 = crud.create_checklist_item(test_db, event.id, {
        "task_name": "Book Venue Caterer",
        "description": "Finalize multi-cuisine menu",
        "priority": "High",
        "deadline": "2 weeks before",
        "status": "Pending",
        "responsible_person": "Aditi",
        "budget_category": "Catering",
    })
    t2 = crud.create_checklist_item(test_db, event.id, {
        "task_name": "Order Floral Centerpieces",
        "description": "Sage and ivory roses",
        "priority": "Medium",
        "deadline": "1 week before",
        "status": "In Progress",
        "responsible_person": "Rahul",
        "budget_category": "Decoration",
    })

    # Retrieve items
    items = crud.get_checklist_items(test_db, event.id)
    assert len(items) == 2
    task_names = [it.task_name for it in items]
    assert "Book Venue Caterer" in task_names
    assert "Order Floral Centerpieces" in task_names

    # Update item status to Completed
    updated = crud.update_checklist_item(test_db, t1.id, {"status": "Completed"})
    assert updated is not None
    assert updated.status == "Completed"

    # Re-fetch and verify persistence
    items_after = crud.get_checklist_items(test_db, event.id)
    completed_count = sum(1 for it in items_after if it.status == "Completed")
    assert completed_count == 1


def test_sqlite_budget_record_lifecycle(test_db):
    """Verify that budget records can be saved and retrieved linked to an event."""
    event = crud.create_event(test_db, {
        "name": "Budget Test Gala",
        "type": "Corporate",
        "location": "Delhi",
        "date": "2026-12-15",
        "guests": 80,
        "budget": 160000.0,
    })

    budget_data = {
        "total_budget": 160000.0,
        "estimated_total": 155000.0,
        "remaining": 5000.0,
        "utilization_percent": 96.88,
        "over_budget": False,
        "categories": {
            "venue": 40000.0,
            "catering": 60000.0,
            "decoration": 25000.0,
            "entertainment": 20000.0,
            "photography": 10000.0,
        }
    }

    record = crud.create_budget_record(test_db, event.id, budget_data)
    assert record.id is not None
    assert record.total_budget == 160000.0
    assert record.remaining == 5000.0

    # Retrieve by event
    fetched = crud.get_budgets_by_event(test_db, event.id)
    assert len(fetched) == 1
    assert fetched[0].categories["catering"] == 60000.0


# -----------------------------------------------------------------------------
# 2. ChromaDB Vector Knowledge Base Retrieval Tests
# -----------------------------------------------------------------------------

def test_chromadb_status_and_collection():
    """Verify that ChromaDB persistent database contains indexed documents and chunks."""
    stats = default_rag_service.get_status()
    assert stats["status"] == "healthy"
    assert stats["total_chunks"] >= 19
    assert stats["total_documents"] >= 6
    assert stats["collection_name"] == "event_planner_knowledge"


def test_chromadb_search_across_domain_categories():
    """Test knowledge retrieval for catering, decoration, venue, and budgeting topics."""
    # Catering search
    cater_hits = default_rag_service.search("dietary restrictions and allergen protocols", category="catering", top_k=2)
    assert len(cater_hits) > 0
    assert "catering" in cater_hits[0]["category"].lower()
    assert cater_hits[0]["score"] > 0.0

    # Decoration search
    decor_hits = default_rag_service.search("floral design lighting color styling", category="decoration", top_k=2)
    assert len(decor_hits) > 0
    assert "decoration" in decor_hits[0]["category"].lower()

    # Budgeting search
    budget_hits = default_rag_service.search("cost saving strategies and benchmark allocations", category="budgeting", top_k=2)
    assert len(budget_hits) > 0
    assert "budgeting" in budget_hits[0]["category"].lower()


def test_chromadb_prompt_context_formatting():
    """Verify that retrieved chunks format into safe, fenced untrusted reference blocks."""
    sample_chunks = [
        {
            "content": "Provide 1 server for every 10 guests for plated dinner service.",
            "category": "catering",
            "source": "catering_and_menu_guide.txt",
            "score": 0.88,
        }
    ]
    formatted = format_retrieved_context(sample_chunks)
    assert "<REFERENCE_KNOWLEDGE_BASE>" in formatted
    assert "</REFERENCE_KNOWLEDGE_BASE>" in formatted
    assert "catering_and_menu_guide.txt" in formatted
    assert "Provide 1 server for every 10 guests" in formatted


# -----------------------------------------------------------------------------
# 3. LangGraph RAG Workflow Integration Tests
# -----------------------------------------------------------------------------

def test_langgraph_rag_workflow_execution():
    """Run full event planning workflow with use_rag=True and verify context injection."""
    event_input = {
        "name": "Integration Gala",
        "type": "Corporate",
        "location": "Bengaluru",
        "date": "2026-12-18",
        "guests": 60,
        "budget": 120000.0,
        "currency": "₹",
        "demo": True,
    }

    plan = run_event_planning_workflow(event_input, use_rag=True)
    assert plan is not None
    assert plan.get("theme") != ""
    assert len(plan.get("palette", [])) >= 2
    assert "rag_sources" in plan
    assert plan.get("grounded_with_rag") is True
    assert len(plan.get("rag_sources", [])) > 0


# -----------------------------------------------------------------------------
# 4. Frontend API Client RAG & Budget Integration Tests
# -----------------------------------------------------------------------------

def test_api_client_rag_methods():
    """Verify that frontend API client can fetch RAG status and query knowledge base."""
    status = api_client.get_rag_status()
    assert "total_chunks" in status
    assert status["total_chunks"] >= 19

    results = api_client.search_rag("catering menu", category="catering", top_k=2)
    assert isinstance(results, list)
    assert len(results) > 0
    assert "source" in results[0]
