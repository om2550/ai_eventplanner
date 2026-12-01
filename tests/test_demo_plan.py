"""Demo plan is deterministic and independent of any Gemini configuration."""
from agents.demo_plan import build_demo_plan


def test_demo_plan_has_expected_sections_without_api_key():
    event = {"name":"Test birthday", "type":"Birthday", "location":"Pune", "date":"2030-01-01", "guests":20, "budget":50000, "currency":"₹"}
    plan = build_demo_plan(event)
    assert plan["source"] == "demo"
    assert plan["overview"] and plan["schedule"] and plan["checklist"]
    assert isinstance(plan["cost_estimates"], dict)


def test_demo_uses_selected_place_as_a_suggestion_not_a_verified_venue():
    event = {"name":"Test", "type":"Wedding", "location":"Pune", "date":"2030-01-01", "guests":20, "budget":50000, "currency":"₹", "selected_venue":{"name":"Hall", "address":"Pune"}}
    plan = build_demo_plan(event)
    assert "Hall" in plan["venue_guidance"][0]
    assert "Confirm capacity" in plan["venue_guidance"][0]
