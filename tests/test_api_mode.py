from agents.event_planner import generate_plan
import config
import pytest


def test_missing_api_key_is_handled(monkeypatch):
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    # event_planner imports the configured key at module load; verify the no-key path explicitly.
    import agents.event_planner as planner
    monkeypatch.setattr(planner, "GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError, match="not configured"):
        generate_plan({"name": "Test"})
import pytest
import agents.event_planner as planner


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def generate_content(self, **kwargs):
        if self.error:
            raise self.error
        return self.response


class FakeClient:
    def __init__(self, response=None, error=None, **kwargs):
        self.models = FakeModels(response, error)


def test_malformed_gemini_json_is_reported(monkeypatch):
    monkeypatch.setattr(planner, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(planner.genai, "Client", lambda **kwargs: FakeClient(response=FakeResponse("not json")))
    with pytest.raises(ValueError, match="malformed JSON"):
        planner.generate_plan({"name": "Test"})


def test_api_failure_is_propagated_for_ui_to_report(monkeypatch):
    monkeypatch.setattr(planner, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(planner.genai, "Client", lambda **kwargs: FakeClient(error=TimeoutError("network timeout")))
    with pytest.raises(TimeoutError, match="network timeout"):
        planner.generate_plan({"name": "Test"})
