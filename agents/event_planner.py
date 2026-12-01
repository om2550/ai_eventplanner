"""Gemini event plan generation and response validation."""
import json
import logging
import math
import re

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL

REQUIRED_LISTS = ("overview", "concept", "decoration", "venue_guidance", "catering", "entertainment", "schedule", "checklist", "saving_tips")
logger = logging.getLogger(__name__)


def validate_plan(plan: dict) -> dict:
    if not isinstance(plan, dict):
        raise ValueError("The AI response was not a JSON object.")
    for key in REQUIRED_LISTS:
        if key not in plan or not isinstance(plan[key], list):
            raise ValueError(f"The AI response is missing a valid '{key}' section.")
    if not isinstance(plan.get("palette"), list) or not plan["palette"]:
        raise ValueError("The AI response did not include a color palette.")
    for color in plan["palette"]:
        if not isinstance(color, dict) or not color.get("name") or not isinstance(color.get("hex"), str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color["hex"]):
            raise ValueError("The AI response contains an invalid palette color.")
    if not isinstance(plan.get("invitation"), str) or not isinstance(plan.get("theme"), str):
        raise ValueError("The AI response is missing the theme or invitation.")
    estimates = plan.get("cost_estimates")
    if not isinstance(estimates, dict):
        raise ValueError("The AI response did not include a valid cost breakdown.")
    if any(not isinstance(key, str) or not key.strip() or not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)) or value < 0 for key, value in estimates.items()):
        raise ValueError("The AI response contains invalid cost estimates.")
    normalized = dict(plan)
    normalized["cost_estimates"] = {key: float(value) for key, value in estimates.items()}
    return normalized


def generate_plan(event: dict) -> dict:
    if not GEMINI_API_KEY:
        raise RuntimeError("Gemini API key is not configured. Add GEMINI_API_KEY to your .env file.")
    prompt = f"""Create a practical event plan as JSON only for this event: {json.dumps(event, default=str)}.
Required keys: overview (array of strings), theme (string), concept (array), palette (array of {{name,hex}}), decoration (array), venue_guidance (array), catering (array), entertainment (array), schedule (array of strings), checklist (array of strings), invitation (string), cost_estimates (object mapping category to non-negative number), saving_tips (array). Use the event currency for cost estimates. If selected_venue is provided, treat it as a user-selected Places suggestion and incorporate its name/address, but do not claim availability, event capacity, booking, or verified price. Do not invent real vendors, contact details, availability, or verified prices. All prices are illustrative suggestions, not quotations. Ensure color HEX codes are valid."""
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7),
        )
        try:
            return validate_plan(json.loads(response.text or ""))
        except (json.JSONDecodeError, TypeError) as exc:
            logger.warning("Gemini response parsing failed; error_type=%s", type(exc).__name__)
            raise ValueError("Gemini returned malformed JSON. Please try again.") from exc
    except Exception as exc:
        logger.warning("Gemini request failed; error_type=%s", type(exc).__name__)
        raise


def friendly_api_error(error: Exception) -> str:
    """Return a safe hint without displaying raw provider messages or credentials."""
    code = getattr(error, "code", None)
    if code in (401, 403):
        return f"Gemini rejected the request (HTTP {code}). Verify the key, API access, and model availability."
    if code == 429:
        return "Gemini rate or quota limit reached. Check your project quota and try again later."
    if isinstance(code, int) and code >= 500:
        return "Gemini is temporarily unavailable. Please try again later."
    if isinstance(code, int):
        return f"Gemini request failed (HTTP {code}). Check the request, key, and API access."
    return f"Gemini request failed ({type(error).__name__}). Check the key, quota, and internet connection."
