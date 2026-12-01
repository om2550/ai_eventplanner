from utils.budget import DEFAULT_ALLOCATIONS, calculate_budget, summarize_estimates


def test_default_allocations_reconcile():
    result = calculate_budget(100000)
    assert result["estimated_total"] == 100000
    assert result["remaining"] == 0
    assert result["categories"]["Food and catering"] == 35000


def test_custom_allocations_are_normalized():
    result = calculate_budget(1000, {"Venue": 1, "Food": 1})
    assert result["categories"] == {"Venue": 500, "Food": 500}


def test_estimates_can_exceed_budget():
    result = summarize_estimates(100, {"Venue": 75, "Food": 50})
    assert result["over_budget"] is True
    assert result["remaining"] == -25


def test_invalid_budget_raises():
    try:
        calculate_budget(0)
        assert False
    except ValueError:
        pass
