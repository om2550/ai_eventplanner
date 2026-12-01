"""LangChain ChatGoogleGenerativeAI factory, error sanitation, and model selection."""
import logging
from typing import Any, Optional
from langchain_google_genai import ChatGoogleGenerativeAI

from config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)

# Supported fallback Gemini model identifier
DEFAULT_SUPPORTED_MODEL = GEMINI_MODEL or "gemini-2.5-flash"


def get_gemini_llm(
    temperature: float = 0.7,
    timeout: float = 35.0,
    max_retries: int = 2,
    model: Optional[str] = None,
    callbacks: Optional[Any] = None,
    **kwargs: Any,
) -> ChatGoogleGenerativeAI:
    """Instantiate and configure LangChain ChatGoogleGenerativeAI model."""
    if not GEMINI_API_KEY:
        raise RuntimeError("Gemini API key is not configured. Add GEMINI_API_KEY to your .env file.")

    target_model = model or DEFAULT_SUPPORTED_MODEL

    return ChatGoogleGenerativeAI(
        model=target_model,
        api_key=GEMINI_API_KEY,
        temperature=temperature,
        timeout=timeout,
        max_retries=max_retries,
        callbacks=callbacks,
        **kwargs,
    )


def friendly_langchain_error(error: Exception) -> str:
    """Return a safe user-facing error message without echoing provider credentials or raw bodies."""
    err_str = str(error).lower()
    err_type = type(error).__name__

    if "401" in err_str or "403" in err_str or "permission_denied" in err_str or "unauthenticated" in err_str:
        return "Gemini authorization failed. Verify your GEMINI_API_KEY, API enablement, and project status."
    if "404" in err_str or "not found" in err_str or "not_found" in err_str:
        return "Configured Gemini model is unavailable. Verify GEMINI_MODEL and your Google AI Studio model access."
    if "429" in err_str or "quota" in err_str or "resource_exhausted" in err_str:
        return "Gemini quota or rate limit reached. Please check your Google AI Studio project quota and retry shortly."
    if "timeout" in err_str or "timed out" in err_str or "deadline" in err_str:
        return "Gemini did not respond in time. Please try again."
    if "500" in err_str or "502" in err_str or "503" in err_str or "unavailable" in err_str:
        return "Gemini service is temporarily unavailable. Please try again in a few moments."
    if "validation" in err_str or "pydantic" in err_str:
        return f"AI response formatting failed validation ({err_type}). Please retry generating the plan."

    return f"AI request failed ({err_type}). Please check your internet connection and API key."
