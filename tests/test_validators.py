from datetime import date
from utils.validators import validate_event
from agents.event_planner import validate_plan
import pytest


def valid_event():
    return {"name":"Test", "location":"Pune", "date":date.today(), "guests":10, "budget":5000, "currency":"₹"}


def test_valid_event_has_no_errors():
    assert validate_event(valid_event()) == []


def test_missing_required_fields_are_reported():
    data = valid_event()
    data.update(name=" ", location="", guests=0, budget=-1)
    errors = validate_event(data)
    assert len(errors) == 4


def test_malformed_plan_is_rejected():
    with pytest.raises(ValueError):
        validate_plan({"overview": "not a list"})


def test_invalid_palette_is_rejected():
    plan = {key: [] for key in ("overview", "concept", "decoration", "venue_guidance", "catering", "entertainment", "schedule", "checklist", "cost_estimates", "saving_tips")}
    plan.update(palette=[{"name":"Bad", "hex":"red"}], invitation="Hi", theme="Test")
    with pytest.raises(ValueError):
        validate_plan(plan)


def test_iso_date_string_is_accepted_from_form():
    data = valid_event()
    data['date'] = date.today().isoformat()
    assert validate_event(data) == []

def test_malformed_iso_date_is_rejected():
    data = valid_event()
    data['date'] = 'not-a-date'
    assert 'Choose a valid event date.' in validate_event(data)

import pytest
from agents.event_planner import validate_plan


def test_cost_estimates_are_an_object_and_reconciled_as_numbers():
    plan = {key: [] for key in ("overview", "concept", "decoration", "venue_guidance", "catering", "entertainment", "schedule", "checklist", "saving_tips")}
    plan.update(palette=[{"name":"Sage", "hex":"#7A9E7E"}], theme="Garden", invitation="Come!", cost_estimates={"Venue": 123.5, "Food": 456})
    result = validate_plan(plan)
    assert result["cost_estimates"] == {"Venue": 123.5, "Food": 456.0}


def test_invalid_cost_estimates_are_rejected():
    plan = {key: [] for key in ("overview", "concept", "decoration", "venue_guidance", "catering", "entertainment", "schedule", "checklist", "saving_tips")}
    plan.update(palette=[{"name":"Sage", "hex":"#7A9E7E"}], theme="Garden", invitation="Come!", cost_estimates={"Venue": float("nan")})
    with pytest.raises(ValueError, match="invalid cost estimates"):
        validate_plan(plan)
