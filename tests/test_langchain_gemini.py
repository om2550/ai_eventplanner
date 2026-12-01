"""Automated tests for LangChain Google Gemini integration with mocked responses.

Zero paid API calls are made during test execution.
"""
import pytest
from unittest.mock import MagicMock
from pydantic import ValidationError

from ai.schemas import EventPlanSchema, PaletteColorSchema
from ai.llm import get_gemini_llm, friendly_langchain_error
from ai.planner import (
    generate_event_plan, generate_theme_and_concept,
    generate_invitation, generate_schedule, generate_checklist
)
import config


# -----------------------------------------------------------------------------
# Schema & Validation Tests
# -----------------------------------------------------------------------------

def test_palette_color_schema_valid_and_invalid():
    """Verify HEX color code format validation."""
    valid = PaletteColorSchema(name="Sage Green", hex="#7A9E7E")
    assert valid.hex == "#7A9E7E"

    # Lowercase should be normalized to uppercase
    valid_lower = PaletteColorSchema(name="Ivory", hex="#f5f0e6")
    assert valid_lower.hex == "#F5F0E6"

    # Invalid HEX codes
    for bad_hex in ["#GGG", "red", "#12345", "123456", "#1234567"]:
        with pytest.raises(ValidationError):
            PaletteColorSchema(name="Bad", hex=bad_hex)


def test_event_plan_schema_cost_estimates_validation():
    """Verify cost estimate parsing and non-negative constraints."""
    plan_data = {
        "overview": ["A great gathering."],
        "theme": "Garden Party",
        "concept": ["Lush greenery and soft lighting."],
        "palette": [{"name": "Sage", "hex": "#7A9E7E"}, {"name": "Ivory", "hex": "#F5F0E6"}],
        "decoration": ["Fairy lights"],
        "venue_guidance": ["Outdoor lawn with rain cover"],
        "catering": ["Seasonal menu"],
        "entertainment": ["Acoustic band"],
        "schedule": ["4:00 PM — Welcome"],
        "checklist": ["Book band"],
        "invitation": "Please join us in the garden!",
        "cost_estimates": {"Venue": 25000.0, "Food": 35000.0, "Decor": 15000.0},
        "saving_tips": ["Seasonal flowers"],
    }
    schema = EventPlanSchema(**plan_data)
    assert schema.cost_estimates["Venue"] == 25000.0
    assert schema.cost_estimates["Food"] == 35000.0

    # Negative costs must be rejected
    plan_data["cost_estimates"]["Venue"] = -500.0
    with pytest.raises(ValidationError):
        EventPlanSchema(**plan_data)


# -----------------------------------------------------------------------------
# LLM Factory & Error Sanitization Tests
# -----------------------------------------------------------------------------

def test_missing_api_key_raises_runtime_error(monkeypatch):
    """Verify missing API key raises helpful RuntimeError."""
    import ai.llm as llm_module
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(llm_module, "GEMINI_API_KEY", "")

    with pytest.raises(RuntimeError, match="not configured"):
        get_gemini_llm()


def test_friendly_langchain_error_sanitization():
    """Verify error sanitizer never leaks API keys or internal secrets."""
    class MockSecretError(Exception):
        pass

    secret_leak_attempt = MockSecretError("API_KEY=AIzaSySecretKeyThatMustNotBeLeaked 403 Forbidden")
    sanitized = friendly_langchain_error(secret_leak_attempt)
    assert "AIzaSy" not in sanitized
    assert "SecretKey" not in sanitized
    assert "authorization failed" in sanitized.lower()

    quota_err = Exception("429 ResourceExhausted: rate limit exceeded")
    assert "quota" in friendly_langchain_error(quota_err).lower()

    timeout_err = Exception("Operation timed out after 30 seconds")
    assert "time" in friendly_langchain_error(timeout_err).lower()


# -----------------------------------------------------------------------------
# Mocked LangChain Chain & Planner Tests
# -----------------------------------------------------------------------------

@pytest.fixture
def mock_valid_plan_schema():
    return EventPlanSchema(
        overview=["A warm celebratory wedding anniversary in Mumbai."],
        theme="Sunset Elegance",
        concept=["Warm ambient lighting, personal photo gallery, soft acoustics."],
        palette=[
            PaletteColorSchema(name="Sunset Amber", hex="#FF7E5F"),
            PaletteColorSchema(name="Warm Ivory", hex="#FEB47B"),
        ],
        decoration=["Candle centerpieces and fairy light drapery."],
        venue_guidance=["Indoor ballroom with ocean view and backup power."],
        catering=["Coastal fusion dinner with welcome mocktails."],
        entertainment=["Live violin duo and short family speech segment."],
        schedule=["6:30 PM — Welcome drinks", "7:30 PM — Speeches", "8:30 PM — Dinner"],
        checklist=["Confirm musicians", "Finalize seating chart", "Test AV setup"],
        invitation="Join us to celebrate 25 years of love and happiness on July 15th in Mumbai!",
        cost_estimates={
            "Venue": 40000.0,
            "Catering": 45000.0,
            "Decoration": 15000.0,
            "Entertainment": 10000.0,
        },
        saving_tips=["Select seasonal local ingredients for catering."],
    )


def test_generate_event_plan_with_mocked_chain(monkeypatch, mock_valid_plan_schema):
    """Verify full LangChain plan generation with mocked ChatGoogleGenerativeAI structured output."""
    import ai.planner as planner_module

    # Mock get_gemini_llm to return a fake model whose structured chain returns mock_valid_plan_schema
    mock_llm = MagicMock()
    mock_structured = MagicMock()
    mock_structured.invoke.return_value = mock_valid_plan_schema

    mock_llm.with_structured_output.return_value = mock_structured
    monkeypatch.setattr(planner_module, "get_gemini_llm", lambda **kwargs: mock_llm)

    # Mock the prompt | structured_llm chain
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = mock_valid_plan_schema
    monkeypatch.setattr(planner_module, "EVENT_PLAN_PROMPT", MagicMock(__or__=lambda self, other: mock_chain))

    event_data = {
        "name": "Silver Anniversary",
        "type": "Anniversary",
        "location": "Mumbai",
        "date": "2030-07-15",
        "guests": 50,
        "budget": 120000.0,
        "currency": "₹",
        "theme": "Sunset Elegance",
    }

    result = generate_event_plan(event_data)
    assert result["source"] == "live"
    assert result["theme"] == "Sunset Elegance"
    assert len(result["palette"]) == 2
    assert result["palette"][0]["hex"] == "#FF7E5F"
    assert "cost_estimates" in result
    assert result["cost_estimates"]["Venue"] == 40000.0


def test_modular_ai_subtasks_with_mocked_llm(monkeypatch):
    """Verify modular task functions invoke respective prompt templates with mocked LLM."""
    import ai.planner as planner_module

    mock_llm = MagicMock()
    mock_response = MagicMock(content="Mocked creative output")

    mock_chain = MagicMock()
    mock_chain.invoke.return_value = mock_response

    monkeypatch.setattr(planner_module, "get_gemini_llm", lambda **kwargs: mock_llm)
    monkeypatch.setattr(planner_module, "THEME_PROMPT", MagicMock(__or__=lambda self, other: mock_chain))
    monkeypatch.setattr(planner_module, "INVITATION_PROMPT", MagicMock(__or__=lambda self, other: mock_chain))
    monkeypatch.setattr(planner_module, "SCHEDULE_PROMPT", MagicMock(__or__=lambda self, other: mock_chain))
    monkeypatch.setattr(planner_module, "CHECKLIST_PROMPT", MagicMock(__or__=lambda self, other: mock_chain))

    event = {"name": "Test Event", "type": "Birthday", "location": "Pune", "date": "2030-01-01", "guests": 20, "budget": 50000, "currency": "₹"}

    theme_out = generate_theme_and_concept(event)
    assert theme_out == "Mocked creative output"

    invite_out = generate_invitation(event, theme="Garden")
    assert invite_out == "Mocked creative output"

    sched_out = generate_schedule(event)
    assert sched_out == "Mocked creative output"

    check_out = generate_checklist(event)
    assert check_out == "Mocked creative output"
