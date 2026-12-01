import pytest
from agents.event_planner import friendly_api_error


def test_gemini_error_message_never_echoes_provider_details_or_secret():
    class ProviderFailure(Exception):
        code = 403
    failure = ProviderFailure("secret-key=do-not-print")
    message = friendly_api_error(failure)
    assert "403" in message
    assert "do-not-print" not in message


def test_gemini_quota_error_is_actionable():
    class ProviderFailure(Exception):
        code = 429
    assert "quota" in friendly_api_error(ProviderFailure()).lower()
