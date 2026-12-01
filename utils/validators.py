"""Input validation helpers for event details."""
from datetime import date


def validate_event(data: dict) -> list[str]:
    errors = []
    if not str(data.get("name", "")).strip():
        errors.append("Enter an event name.")
    if not str(data.get("location", "")).strip():
        errors.append("Enter an event location.")
    event_date = data.get("date")
    if isinstance(event_date, str):
        try:
            date.fromisoformat(event_date)
        except ValueError:
            errors.append("Choose a valid event date.")
    elif not isinstance(event_date, date):
        errors.append("Choose a valid event date.")
    guests = data.get("guests")
    if not isinstance(guests, int) or isinstance(guests, bool) or guests < 1:
        errors.append("Guest count must be at least 1.")
    budget = data.get("budget")
    if not isinstance(budget, (int, float)) or isinstance(budget, bool) or budget <= 0:
        errors.append("Budget must be greater than zero.")
    if not str(data.get("currency", "")).strip():
        errors.append("Choose a budget currency.")
    return errors
