"""Tests for Advanced LLM Event Content Generation, Semantic RAG Knowledge Retrieval,
and Main-Window Content Display Enhancements.
"""
import pytest
from typing import Dict, Any

from agents.demo_plan import build_demo_plan
from rag.retriever import expand_semantic_query, format_retrieved_context
from rag.service import default_rag_service
from ai.workflow.nodes import (
    requirement_analysis_node,
    rag_retrieval_node,
    theme_and_palette_node,
    final_plan_assembly_node,
)


def test_demo_plan_target_counts_and_structure():
    """Verify that build_demo_plan satisfies all required section counts,
    realistic Indian pricing, and structured item details.
    """
    event = {
        "name": "Aarav & Meera Wedding Sangeet",
        "type": "Wedding",
        "theme": "Royal Rajasthani Heritage & Contemporary Elegance",
        "guests": 150,
        "budget": 600000.0,
        "currency": "₹",
        "location": "Pune, Maharashtra (Tier-2)",
        "date": "2026-12-18",
        "budget_tier": "balanced",
    }
    plan = build_demo_plan(event)

    # 1. Executive Event Overview (6-10 structured bullet points)
    overview = plan.get("overview", [])
    assert len(overview) >= 6, f"Expected >= 6 overview points, got {len(overview)}"
    assert any("Event Concept:" in pt for pt in overview)
    assert any("Core Objectives:" in pt for pt in overview)

    # 2. Theme & Creative Direction (8-12 concept points, 5-role palette)
    concept = plan.get("concept", [])
    assert len(concept) >= 8, f"Expected >= 8 concept points, got {len(concept)}"

    palette = plan.get("palette", [])
    assert len(palette) >= 5, f"Expected 5-role palette, got {len(palette)}"
    roles = {p.get("role") for p in palette}
    assert "Dominant / Primary" in roles
    assert "Accent / Spark" in roles

    # 3. Decoration Planning (8-12 zones with materials, quantity, cost, setup, alternative)
    decor_zones = plan.get("detailed_decoration", [])
    assert len(decor_zones) >= 8, f"Expected >= 8 decor zones, got {len(decor_zones)}"
    for z in decor_zones:
        assert z.get("zone"), "Zone name missing"
        assert z.get("description"), "Concept/description missing"
        assert z.get("suggested_materials"), "Suggested materials missing"
        assert z.get("quantity_guidance"), "Quantity guidance missing"
        assert z.get("estimated_cost_range"), "Estimated cost range missing"
        assert z.get("setup_complexity"), "Setup complexity missing"
        assert z.get("lower_cost_alternative"), "Lower-cost alternative missing"

    # 4. Venue Selection (6-10 points)
    venue = plan.get("venue_guidance", [])
    assert len(venue) >= 6, f"Expected >= 6 venue criteria, got {len(venue)}"

    # 5. Catering & Dietary Planning (8-12 points, Indian courses, portions, allergen protocols)
    catering = plan.get("catering", [])
    assert len(catering) >= 8, f"Expected >= 8 catering points, got {len(catering)}"
    assert any("Jain" in c for c in catering), "Expected Jain dietary protocols in catering"
    assert any("Allergen" in c or "Dietary" in c or "Station" in c for c in catering), "Expected allergen protocols"

    # 6. Entertainment (6-10 points)
    entertainment = plan.get("entertainment", [])
    assert len(entertainment) >= 6, f"Expected >= 6 entertainment points, got {len(entertainment)}"

    # 7. Schedule & Timeline (8-15 non-overlapping milestones)
    sched = plan.get("detailed_schedule", [])
    assert len(sched) >= 8, f"Expected >= 8 schedule milestones, got {len(sched)}"
    for s in sched:
        assert s.get("start_time") and s.get("end_time")
        assert s.get("activity")
        assert s.get("duration_minutes") > 0

    # 8. Invitation & Guest Communication (Formal + WhatsApp draft)
    assert plan.get("invitation"), "Formal invitation missing"
    assert plan.get("whatsapp_invitation"), "WhatsApp broadcast invitation missing"

    # 9. Preparation Checklist (12-20 actionable tasks)
    checklist = plan.get("checklist", [])
    assert len(checklist) >= 12, f"Expected >= 12 checklist tasks, got {len(checklist)}"

    # 10. Cost estimates & saving tips
    assert plan.get("cost_estimates"), "Cost estimates missing"
    assert len(plan.get("saving_tips", [])) >= 5, "Expected >= 5 money saving tips"


def test_semantic_query_expansion():
    """Verify semantic query expansion enriches queries with domain keywords."""
    expanded_cat = expand_semantic_query("catering dietary", "catering")
    assert isinstance(expanded_cat, list)
    cat_text = " ".join(expanded_cat).lower()
    assert "portion" in cat_text or "allergen" in cat_text or "jain" in cat_text
    assert "catering dietary" in cat_text

    expanded_decor = expand_semantic_query("entrance floral", "decoration")
    decor_text = " ".join(expanded_decor).lower()
    assert "fabric" in decor_text or "lighting" in decor_text or "stage" in decor_text
    assert "entrance floral" in decor_text

    # Unrecognized category returns original query cleanly in list
    assert expand_semantic_query("general query", "unknown_category") == ["general query"]


def test_multi_domain_rag_retrieval_and_diversity():
    """Verify ChromaDB multi-domain retrieval retrieves 8-14 chunks across categories
    while enforcing document diversity protection (max 3 chunks per document).
    """
    event = {
        "name": "Corporate Tech Summit 2026",
        "type": "Conference",
        "theme": "Innovation & Future Tech",
        "guests": 200,
        "budget": 500000.0,
        "currency": "₹",
        "location": "Bangalore",
        "date": "2026-11-30",
    }
    result = default_rag_service.retrieve_context_for_event(event, max_total_chunks=14)

    assert result["has_knowledge"] is True
    chunks = result["chunks"]
    assert 8 <= len(chunks) <= 14, f"Expected 8-14 chunks, got {len(chunks)}"

    # Verify diversity protection: no doc should have > 3 chunks
    doc_chunk_counts: Dict[str, int] = {}
    for c in chunks:
        doc_chunk_counts[c["doc_id"]] = doc_chunk_counts.get(c["doc_id"], 0) + 1
    for doc_id, count in doc_chunk_counts.items():
        assert count <= 3, f"Document {doc_id} exceeded max 3 chunks (got {count})"

    # Verify multiple domain categories are represented
    categories = result["categories"]
    assert len(categories) >= 3, f"Expected at least 3 categories, got {len(categories)}"

    # Verify prompt context formatting groups by category headers
    formatted = format_retrieved_context(chunks)
    assert "=== DOMAIN CATEGORY:" in formatted
    assert "[Reference Document" in formatted


def test_langgraph_nodes_preserve_overview_and_rag():
    """Verify that LangGraph workflow nodes properly pass RAG context and preserve overview."""
    state = {
        "event_data": {
            "name": "Priya's 25th Birthday",
            "type": "Birthday",
            "theme": "Sunset Boho Chic",
            "guests": 50,
            "budget": 150000.0,
            "currency": "₹",
            "location": "Mumbai (Tier-1 Metro)",
            "date": "2026-10-15",
            "budget_tier": "balanced",
        },
        "retrieved_context": "",
        "retrieved_chunks": [],
        "rag_sources": [],
        "errors": [],
    }

    # Step 1: Requirement Analysis Node
    analysis_update = requirement_analysis_node(state)
    state.update(analysis_update)
    assert "analysis" in state
    assert len(state.get("retrieval_queries", [])) == 6

    # Step 2: RAG Retrieval Node
    rag_update = rag_retrieval_node(state)
    state.update(rag_update)
    assert len(state["retrieved_chunks"]) >= 8
    assert len(state["rag_sources"]) >= 3
    assert "=== DOMAIN CATEGORY:" in state["rag_context_text"]

    # Step 3: Verify Demo/Fallback Plan preserves overview in assembly node
    demo_plan = build_demo_plan(state["event_data"])
    state["plan_dict"] = demo_plan
    assembly_update = final_plan_assembly_node(state)
    state.update(assembly_update)

    final_plan = state["final_plan"]
    overview = final_plan.get("overview", [])
    assert len(overview) >= 6, f"Expected preserved overview >= 6 items, got {len(overview)}"
    assert final_plan.get("retrieved_chunks") is not None
