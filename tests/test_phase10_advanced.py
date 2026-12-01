"""Automated test suite for Phase 10: Advanced AI Event Planning, Real-World Intelligence, and Functionality Upgrade."""
import pytest
from datetime import datetime, timezone

from utils.budget import (
    calculate_budget, summarize_estimates, calculate_budget_advanced,
    generate_budget_scenarios, compare_budget_matrix, apply_priority_weighting,
    get_base_allocations_for_type, DEFAULT_ALLOCATIONS
)
from utils.color_palette import (
    is_valid_hex, get_relative_luminance, get_contrast_ratio,
    get_readable_text_color, generate_coordinated_palette
)
from utils.decoration_planner import build_detailed_decoration_plan
from utils.catering_and_entertainment import (
    build_detailed_catering_plan, build_detailed_entertainment_plan
)
from utils.schedule_and_timeline import (
    build_detailed_schedule, build_default_checklist_items
)
from utils.maps import evaluate_venue_suitability, search_nearby_amenities
from ai.workflow.refinement import refine_event_plan
from utils.pdf_generator import create_event_pdf
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from database.session import Base
from database import crud


# In-memory test database fixture for checklist persistence
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


# -----------------------------------------------------------------------------
# 1. Budget Intelligence Tests
# -----------------------------------------------------------------------------

def test_budget_event_type_allocations():
    wedding_alloc = get_base_allocations_for_type("Wedding")
    corp_alloc = get_base_allocations_for_type("Corporate")
    assert "Catering" in wedding_alloc
    assert "Equipment" in corp_alloc
    assert round(sum(wedding_alloc.values()), 2) == 1.0
    assert round(sum(corp_alloc.values()), 2) == 1.0


def test_budget_priority_weighting():
    base = get_base_allocations_for_type("Wedding")
    # Priority for catering set to maximum (5), others lower
    weighted = apply_priority_weighting(base, priorities={"catering": 5, "decoration": 1})
    assert weighted["Catering"] > base["Catering"]
    assert round(sum(weighted.values()), 2) == 1.0


def test_calculate_budget_advanced_reconciliation():
    total_budget = 150000.0
    guests = 60
    res = calculate_budget_advanced(total_budget, guests=guests, event_type="Wedding")
    assert res["total_budget"] == total_budget
    assert res["cost_per_guest"] == round(total_budget / guests, 2)
    assert res["is_reconciled"] is True
    # Exact reconciliation to the cent
    assert round(sum(res["categories"].values()), 2) == total_budget
    assert res["contingency_amount"] > 0


def test_generate_budget_scenarios():
    total_budget = 200000.0
    scens = generate_budget_scenarios(total_budget, guests=80, event_type="Corporate")
    assert "economical" in scens
    assert "balanced" in scens
    assert "premium" in scens
    eco = scens["economical"]
    bal = scens["balanced"]
    prem = scens["premium"]
    assert eco["total"] < bal["total"]
    assert prem["total"] > bal["total"]
    assert eco["savings_vs_budget"] > 0


def test_budget_comparison_matrix():
    matrix = compare_budget_matrix(
        initial_budget=100000,
        recommended_categories={"Venue": 25000, "Catering": 35000, "Decor": 15000},
        revised_categories={"Venue": 20000, "Catering": 40000, "Decor": 15000},
        actual_quotations={"Venue": 22000, "Catering": 38000},
    )
    assert len(matrix["rows"]) >= 3
    venue_row = next(r for r in matrix["rows"] if r["category"] == "Venue")
    assert venue_row["actual_quote"] == 22000
    assert venue_row["variance"] == 2000.0  # 22000 actual - 20000 revised


# -----------------------------------------------------------------------------
# 2. Color Palette & WCAG Contrast Tests
# -----------------------------------------------------------------------------

def test_hex_code_validation():
    assert is_valid_hex("#FFFFFF") is True
    assert is_valid_hex("#15803D") is True
    assert is_valid_hex("#abc") is False  # requires 6 digits
    assert is_valid_hex("15803D") is False  # requires leading #
    assert is_valid_hex("#GGGGGG") is False  # invalid hex characters


def test_wcag_contrast_calculation():
    # Contrast between black and white should be maximum 21.0
    contrast = get_contrast_ratio("#000000", "#FFFFFF")
    assert contrast >= 20.0
    # Contrast between identical colors should be 1.0
    assert get_contrast_ratio("#15803D", "#15803D") == 1.0

    readable_on_dark = get_readable_text_color("#0D281E")
    assert readable_on_dark == "#FFFFFF"
    readable_on_light = get_readable_text_color("#FDFBF7")
    assert readable_on_light == "#0F172A"


def test_generate_coordinated_palette():
    palette = generate_coordinated_palette("Royal Emerald", "Wedding")
    assert len(palette) == 5
    roles = [c["role"] for c in palette]
    assert "Primary" in roles
    assert "Secondary" in roles
    assert "Accent" in roles
    assert "Background" in roles
    assert "Neutral" in roles
    for c in palette:
        assert is_valid_hex(c["hex"])


# -----------------------------------------------------------------------------
# 3. Decoration Planner Tests
# -----------------------------------------------------------------------------

def test_decoration_plan_generation():
    decor = build_detailed_decoration_plan("Sunset Terracotta", "Wedding", guests=100)
    assert len(decor) == 10
    zones = [d["zone"] for d in decor]
    assert "Entrance & Welcome Arch" in zones
    assert "Main Stage & Presentation Area" in zones
    assert "Table Arrangements & Centerpieces" in zones
    assert "Ambient & Architectural Lighting" in zones
    assert "Interactive Photo Booth" in zones
    for d in decor:
        assert "suggested_materials" in d
        assert "estimated_cost_range" in d
        assert "priority" in d


# -----------------------------------------------------------------------------
# 4. Catering & Entertainment Tests
# -----------------------------------------------------------------------------

def test_catering_plan_generation():
    cater = build_detailed_catering_plan("Wedding", guests=100, cuisine="Indian", budget_tier="balanced")
    assert "courses" in cater
    assert len(cater["courses"]["starters"]) >= 3
    assert len(cater["courses"]["mains"]) >= 3
    assert cater["estimated_cost_per_person"] > 0
    assert cater["total_estimated_catering_cost"] == cater["estimated_cost_per_person"] * 100
    assert len(cater["dietary_and_allergen_protocols"]) >= 3


def test_entertainment_plan_generation():
    ent = build_detailed_entertainment_plan("Corporate", guests=80)
    assert len(ent) >= 3
    categories = [e["category"] for e in ent]
    assert any("Keynote" in c or "Speaker" in c for c in categories)


# -----------------------------------------------------------------------------
# 5. Scheduling & Pre-Event Timeline Tests
# -----------------------------------------------------------------------------

def test_detailed_schedule_generation():
    sched = build_detailed_schedule("Wedding", "2026-12-15", start_time_str="17:00")
    timeline = sched["day_of_timeline"]
    assert len(timeline) >= 6
    # Non-overlapping verification: start of next slot matches end of previous
    for i in range(len(timeline) - 1):
        assert timeline[i]["end_time"] == timeline[i + 1]["start_time"]
    assert len(sched["pre_event_milestones"]) >= 4


# -----------------------------------------------------------------------------
# 6. Persistent Checklist SQLite Tests
# -----------------------------------------------------------------------------

def test_checklist_crud_persistence():
    db = TestingSessionLocal()
    try:
        # Create user and event
        user = crud.create_user(db, {
            "full_name": "Checklist Tester",
            "email": "chk@example.com",
            "username": "chkuser",
            "hashed_password": "hashed_secret",
        })
        event = crud.create_event(db, {
            "name": "Checklist Test Gala",
            "type": "Corporate",
            "location": "Mumbai",
            "date": "2026-12-20",
            "guests": 100,
            "budget": 250000.0,
            "user_id": user.id,
        })

        # Create checklist item
        item = crud.create_checklist_item(db, event.id, {
            "task_name": "Sign Venue Contract",
            "priority": "High",
            "deadline": "2 Weeks Prior",
            "status": "Pending",
            "responsible_person": "Organizer",
            "budget_category": "Venue",
        })
        assert item.id is not None
        assert item.status == "Pending"

        # Retrieve items
        items = crud.get_checklist_items(db, event.id)
        assert len(items) == 1

        # Update item status to Completed
        updated = crud.update_checklist_item(db, item.id, {"status": "Completed"})
        assert updated.status == "Completed"

        # Delete item
        deleted = crud.delete_checklist_item(db, item.id)
        assert deleted is True
        assert len(crud.get_checklist_items(db, event.id)) == 0
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 7. Plan Refinement Tests
# -----------------------------------------------------------------------------

def test_refine_event_plan_budget_reduction():
    current_plan = {
        "overview": ["Overview baseline."],
        "theme": "Contemporary Elegance",
        "concept": ["Concept baseline."],
        "palette": [{"name": "Emerald", "hex": "#15803D"}],
        "cost_estimates": {"Decoration": 20000.0, "Catering": 40000.0},
        "saving_tips": ["Baseline tip."],
    }
    event = {"budget": 100000, "guests": 50, "type": "Birthday", "currency": "₹"}
    res = refine_event_plan(current_plan, event, "Reduce decoration costs by 20%")
    assert "refined_plan" in res
    assert res["refined_plan"]["cost_estimates"]["Decoration"] == 16000.0
    assert "cost_estimates" in res["modified_sections"]


def test_refine_event_plan_theme_change():
    current_plan = {
        "overview": ["Overview baseline."],
        "theme": "Old Theme",
        "concept": ["Old concept."],
        "palette": [{"name": "Old", "hex": "#333333"}],
        "cost_estimates": {"Venue": 20000.0},
    }
    event = {"budget": 100000, "guests": 50, "type": "Birthday", "currency": "₹"}
    res = refine_event_plan(current_plan, event, "Suggest a sunset terracotta theme")
    assert "Sunset" in res["refined_plan"]["theme"]
    assert len(res["refined_plan"]["palette"]) >= 4


# -----------------------------------------------------------------------------
# 8. Real-World Venue Suitability Evaluation Tests
# -----------------------------------------------------------------------------

def test_evaluate_venue_suitability():
    venue = {
        "name": "Grand Emerald Banquet & Convention Hall",
        "address": "123 Heritage Way, Pune",
        "rating": 4.5,
        "user_rating_count": 120,
        "primary_type": "Banquet Hall",
        "business_status": "OPERATIONAL",
        "maps_url": "https://maps.google.com/?cid=123",
    }
    event = {
        "type": "Wedding",
        "guests": 150,
        "venue_type": "Indoor",
        "budget": 300000,
    }
    eval_res = evaluate_venue_suitability(venue, event)
    assert eval_res["suitability_score"] >= 80
    assert eval_res["suitability_grade"] in ["Highly Recommended", "Recommended"]
    assert len(eval_res["advantages"]) >= 2
    assert "disclaimer" in eval_res["important_disclaimer"].lower() or "google maps" in eval_res["important_disclaimer"].lower()


# -----------------------------------------------------------------------------
# 9. 14-Section PDF Generation Tests
# -----------------------------------------------------------------------------

def test_14_section_pdf_generation():
    event = {
        "name": "Ananya & Rohan Wedding Gala",
        "type": "Wedding",
        "location": "Pune, Maharashtra",
        "date": "2026-12-18",
        "duration_hours": 6.0,
        "guests": 150,
        "budget": 500000.0,
        "currency": "₹",
        "selected_venue": {
            "name": "Royal Palms Resort",
            "address": "Koregaon Park, Pune",
            "rating": 4.6,
            "user_rating_count": 210,
            "maps_url": "https://maps.google.com/?q=Royal+Palms",
        },
    }
    plan = {
        "overview": ["Grand wedding celebration with traditional rituals and modern evening reception."],
        "theme": "Royal Emerald & Champagne Gold",
        "concept": ["Timeless heritage aesthetics paired with luxury floral installations."],
        "palette": generate_coordinated_palette("Royal Emerald", "Wedding"),
        "venue_guidance": ["Ensure outdoor lawn sound check by 4:00 PM."],
        "catering": ["Royal Awadhi & Mughlai 5-course banquet with live Chaat counters."],
        "entertainment": ["Bilingual Emcee, live Sufi band, and celebrity wedding DJ."],
        "schedule": ["05:00 PM: Guest Arrival", "06:30 PM: Grand Couple Entrance", "08:30 PM: Dinner"],
        "checklist": ["Lock floral contract", "Finalize seating chart", "Distribute return favors"],
        "saving_tips": ["Bundle lighting and audio under a single AV supplier."],
    }
    budget = calculate_budget_advanced(500000.0, guests=150, event_type="Wedding")

    pdf_bytes = create_event_pdf(event, plan, budget)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 2000
    assert pdf_bytes.startswith(b"%PDF-")
