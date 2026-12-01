"""HTTP Client for Streamlit to communicate with the FastAPI backend.

Decouples frontend UI logic from backend business logic while maintaining
resilient fallbacks if the backend process is restarting.
"""
from typing import Optional, Dict, Any, List, Tuple
import os
import httpx

from config import BACKEND_API_URL
from utils.maps import MapsError

DEFAULT_BACKEND_URL = BACKEND_API_URL or os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000")


class BackendError(RuntimeError):
    """Raised when the backend API returns an error."""


class BackendConnectionError(BackendError):
    """Raised when the FastAPI backend is offline or unreachable."""


class BackendTimeoutError(BackendError):
    """Raised when the FastAPI backend is online but a request timed out."""


class BackendHTTPError(BackendError):
    """Raised when the FastAPI backend returns an HTTP error status code."""

    def __init__(self, message: str, status_code: int = 500, detail: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


def _extract_error_detail(res: httpx.Response, fallback: str = "Request failed") -> str:
    """Safely parse FastAPI JSON or text error payloads into a concise string."""
    try:
        body = res.json()
        if isinstance(body, dict) and "detail" in body:
            detail = body["detail"]
            if isinstance(detail, list):
                parts = []
                for item in detail:
                    if isinstance(item, dict):
                        loc = ".".join(str(x) for x in item.get("loc", []) if x != "body")
                        msg = str(item.get("msg", item))
                        parts.append(f"{loc}: {msg}" if loc else msg)
                    else:
                        parts.append(str(item))
                return "; ".join(parts) if parts else fallback
            if detail:
                return str(detail)
        if isinstance(body, dict) and body.get("message"):
            return str(body["message"])
    except Exception:
        pass
    text = (res.text or "").strip()
    if text:
        return text[:300]
    return res.reason_phrase or fallback


class EventPlannerAPIClient:
    def __init__(
        self,
        base_url: str = DEFAULT_BACKEND_URL,
        timeout: float = 30.0,
        generate_timeout: Optional[float] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.generate_timeout = generate_timeout
        self.token: Optional[str] = None
        self.user: Optional[Dict[str, Any]] = None

    def set_token(self, token: Optional[str], user: Optional[Dict[str, Any]] = None) -> None:
        """Store authentication bearer token and user metadata in client state."""
        self.token = token
        self.user = user

    def clear_token(self) -> None:
        """Clear authentication credentials."""
        self.token = None
        self.user = None

    def get_headers(self) -> Dict[str, str]:
        """Construct request headers including bearer authentication when token exists."""
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    # -------------------------------------------------------------------------
    # Authentication Methods
    # -------------------------------------------------------------------------

    def register(
        self,
        full_name: str,
        email: str,
        username: str,
        password: str,
        confirm_password: str,
        terms_accepted: bool = True,
    ) -> Dict[str, Any]:
        """Register a new customer account via POST /api/v1/auth/register."""
        payload = {
            "full_name": full_name,
            "email": email,
            "username": username,
            "password": password,
            "confirm_password": confirm_password,
            "terms_accepted": terms_accepted,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/v1/auth/register", json=payload)
                if res.status_code in (200, 201):
                    data = res.json()
                    self.set_token(data.get("access_token"), data.get("user"))
                    return data
                detail = res.json().get("detail", "Registration failed.")
                raise BackendError(detail)
        except (httpx.ConnectError, httpx.RequestError) as exc:
            raise BackendError(f"FastAPI backend unreachable at {self.base_url}. Please ensure server is running.") from exc

    def login(self, identifier: str, password: str) -> Dict[str, Any]:
        """Sign in with email/username and password via POST /api/v1/auth/login."""
        payload = {"identifier": identifier, "password": password}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/v1/auth/login", json=payload)
                if res.status_code == 200:
                    data = res.json()
                    self.set_token(data.get("access_token"), data.get("user"))
                    return data
                detail = res.json().get("detail", "Invalid email/username or password.")
                raise BackendError(detail)
        except (httpx.ConnectError, httpx.RequestError) as exc:
            raise BackendError(f"FastAPI backend unreachable at {self.base_url}. Please ensure server is running.") from exc

    def get_me(self) -> Optional[Dict[str, Any]]:
        """Fetch current authenticated user profile via GET /api/v1/auth/me."""
        if not self.token:
            return None
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(f"{self.base_url}/api/v1/auth/me", headers=self.get_headers())
                if res.status_code == 200:
                    self.user = res.json()
                    return self.user
                self.clear_token()
                return None
        except Exception:
            return None

    def logout(self) -> bool:
        """Sign out current user via POST /api/v1/auth/logout."""
        try:
            if self.token:
                with httpx.Client(timeout=5.0) as client:
                    client.post(f"{self.base_url}/api/v1/auth/logout", headers=self.get_headers())
        except Exception:
            pass
        finally:
            self.clear_token()
        return True

    def forgot_password(self, email: str) -> Dict[str, Any]:
        """Request password reset via POST /api/v1/auth/forgot-password."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/v1/auth/forgot-password", json={"email": email})
                if res.status_code == 200:
                    return res.json()
                detail = res.json().get("detail", "Password reset request failed.")
                raise BackendError(detail)
        except (httpx.ConnectError, httpx.RequestError) as exc:
            raise BackendError(f"FastAPI backend unreachable at {self.base_url}.") from exc

    def reset_password(self, token: str, new_password: str, confirm_password: str) -> Dict[str, Any]:
        """Reset password using reset token via POST /api/v1/auth/reset-password."""
        payload = {"token": token, "new_password": new_password, "confirm_password": confirm_password}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/v1/auth/reset-password", json=payload)
                if res.status_code == 200:
                    return res.json()
                detail = res.json().get("detail", "Password reset failed.")
                raise BackendError(detail)
        except (httpx.ConnectError, httpx.RequestError) as exc:
            raise BackendError(f"FastAPI backend unreachable at {self.base_url}.") from exc

    def change_password(self, current_password: str, new_password: str, confirm_password: str) -> Dict[str, Any]:
        """Change password for authenticated user via POST /api/v1/auth/change-password."""
        payload = {
            "current_password": current_password,
            "new_password": new_password,
            "confirm_password": confirm_password,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/v1/auth/change-password", json=payload, headers=self.get_headers())
                if res.status_code == 200:
                    return res.json()
                detail = res.json().get("detail", "Failed to change password.")
                raise BackendError(detail)
        except (httpx.ConnectError, httpx.RequestError) as exc:
            raise BackendError(f"FastAPI backend unreachable at {self.base_url}.") from exc

    # -------------------------------------------------------------------------
    # Core Health & Validation
    # -------------------------------------------------------------------------

    def check_health(self) -> bool:
        """Check if FastAPI backend is online and healthy."""
        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.get(f"{self.base_url}/api/v1/health")
                return res.status_code == 200 and res.json().get("status") in ("ok", "healthy")
        except Exception:
            return False

    def validate_event(self, data: Dict[str, Any]) -> List[str]:
        """Validate event details via POST /api/events/validate with local fallback."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/events/validate", json=data)
                if res.status_code == 200:
                    return res.json().get("errors", [])
        except Exception:
            from utils.validators import validate_event
            return validate_event(data)
        from utils.validators import validate_event
        return validate_event(data)

    def calculate_budget(self, total_budget: float, allocations: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        """Calculate deterministic budget shares via POST /api/budget/calculate."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {"total_budget": total_budget, "allocations": allocations}
                res = client.post(f"{self.base_url}/api/budget/calculate", json=payload)
                if res.status_code == 200:
                    return res.json()
                raise BackendError(res.json().get("detail", "Budget calculation failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.budget import calculate_budget
            return calculate_budget(total_budget, allocations)

    def calculate_advanced_budget(
        self,
        total_budget: float,
        guests: int = 50,
        event_type: str = "Birthday",
        priorities: Optional[Dict[str, int]] = None,
        custom_allocations: Optional[Dict[str, float]] = None,
        currency: str = "₹",
    ) -> Dict[str, Any]:
        """Calculate advanced budget with priority weighting and cost-per-guest metrics."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {
                    "total_budget": total_budget,
                    "guests": guests,
                    "event_type": event_type,
                    "priorities": priorities,
                    "custom_allocations": custom_allocations,
                    "currency": currency,
                }
                res = client.post(f"{self.base_url}/api/budget/advanced", json=payload)
                if res.status_code == 200:
                    return res.json()
        except (httpx.ConnectError, httpx.RequestError):
            pass
        from utils.budget import calculate_budget_advanced
        return calculate_budget_advanced(total_budget, guests, event_type, priorities, custom_allocations, currency)

    def generate_budget_scenarios(
        self,
        total_budget: float,
        guests: int = 50,
        event_type: str = "Birthday",
        priorities: Optional[Dict[str, int]] = None,
        currency: str = "₹",
    ) -> Dict[str, Any]:
        """Generate Economical, Balanced, and Premium deterministic budget scenarios."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {
                    "total_budget": total_budget,
                    "guests": guests,
                    "event_type": event_type,
                    "priorities": priorities,
                    "currency": currency,
                }
                res = client.post(f"{self.base_url}/api/budget/scenarios", json=payload)
                if res.status_code == 200:
                    return res.json()
        except (httpx.ConnectError, httpx.RequestError):
            pass
        from utils.budget import generate_budget_scenarios
        return generate_budget_scenarios(total_budget, guests, event_type, priorities, currency)

    def compare_budget(
        self,
        initial_budget: float,
        recommended_categories: Dict[str, float],
        revised_categories: Optional[Dict[str, float]] = None,
        actual_quotations: Optional[Dict[str, float]] = None,
        currency: str = "₹",
    ) -> Dict[str, Any]:
        """Compare initial, recommended, revised, and actual quotations."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {
                    "initial_budget": initial_budget,
                    "recommended_categories": recommended_categories,
                    "revised_categories": revised_categories,
                    "actual_quotations": actual_quotations,
                    "currency": currency,
                }
                res = client.post(f"{self.base_url}/api/budget/compare", json=payload)
                if res.status_code == 200:
                    return res.json()
        except (httpx.ConnectError, httpx.RequestError):
            pass
        from utils.budget import compare_budget_matrix
        return compare_budget_matrix(initial_budget, recommended_categories, revised_categories, actual_quotations, currency)

    def summarize_budget(self, total_budget: float, estimates: Dict[str, float]) -> Dict[str, Any]:
        """Summarize suggested estimates via POST /api/budget/summarize."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {"total_budget": total_budget, "estimates": estimates}
                res = client.post(f"{self.base_url}/api/budget/summarize", json=payload)
                if res.status_code == 200:
                    return res.json()
                raise BackendError(res.json().get("detail", "Budget summary failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.budget import summarize_estimates
            return summarize_estimates(total_budget, estimates)

    def generate_plan(
        self,
        event: Dict[str, Any],
        demo: bool = False,
        use_rag: bool = True,
        save_to_db: bool = False,
        event_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate event plan via POST /api/v1/events/generate, invoking the LangGraph multi-agent workflow."""
        payload = dict(event)
        payload["demo"] = demo

        params: Dict[str, Any] = {"use_rag": use_rag}
        if save_to_db:
            params["save_to_db"] = True
        if event_id:
            params["event_id"] = event_id

        if self.generate_timeout is not None:
            read_timeout = self.generate_timeout
        elif not demo and self.timeout == 30.0:
            # Multi-agent Gemini workflows with RAG and revision cycles routinely exceed 30s
            read_timeout = 180.0
        else:
            read_timeout = self.timeout

        req_timeout = httpx.Timeout(
            connect=min(5.0, read_timeout),
            read=read_timeout,
            write=min(15.0, max(read_timeout, 5.0)),
            pool=min(5.0, read_timeout),
        )
        endpoint = f"{self.base_url}/api/v1/events/generate"

        try:
            with httpx.Client(timeout=req_timeout) as client:
                res = client.post(
                    endpoint,
                    json=payload,
                    params=params,
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    try:
                        return res.json()
                    except Exception as json_exc:
                        raise BackendHTTPError(
                            f"Invalid JSON response from FastAPI at {endpoint}: {json_exc}",
                            status_code=200,
                            detail=str(json_exc),
                        ) from json_exc

                detail = _extract_error_detail(res, "Plan generation failed")
                if res.status_code == 422:
                    raise ValueError(detail)
                raise BackendHTTPError(detail, status_code=res.status_code, detail=detail)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            if demo:
                # Deterministic offline demo template without AI or LangGraph execution
                from agents.demo_plan import build_demo_plan
                plan = build_demo_plan(event)
                plan["source"] = "demo"
                return plan
            raise BackendConnectionError(
                f"FastAPI backend is offline or unreachable at {self.base_url}. "
                "Live AI planning requires the FastAPI backend service. "
                "Please start the backend with: python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000"
            ) from exc
        except httpx.TimeoutException as exc:
            if demo:
                from agents.demo_plan import build_demo_plan
                plan = build_demo_plan(event)
                plan["source"] = "demo"
                return plan
            raise BackendTimeoutError(
                f"Request to {endpoint} timed out after {read_timeout:.0f}s while waiting for the "
                "multi-agent Gemini workflow to finish. FastAPI is online, but AI generation exceeded the timeout."
            ) from exc
        except httpx.RequestError as exc:
            if demo:
                from agents.demo_plan import build_demo_plan
                plan = build_demo_plan(event)
                plan["source"] = "demo"
                return plan
            raise BackendError(
                f"Communication error with FastAPI at {endpoint} ({type(exc).__name__}): {exc}"
            ) from exc

    def refine_plan(
        self,
        current_plan: Dict[str, Any],
        event_data: Dict[str, Any],
        instruction: str,
        event_id: Optional[str] = None,
        plan_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Refine target components of an event plan via POST /api/v1/plans/refine."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload: Dict[str, Any] = {
                    "current_plan": current_plan,
                    "event": event_data,
                    "instruction": instruction,
                }
                resolved_event_id = event_id or (event_data.get("id") if isinstance(event_data, dict) else None)
                resolved_plan_id = plan_id or (current_plan.get("id") if isinstance(current_plan, dict) else None)
                if resolved_event_id:
                    payload["event_id"] = resolved_event_id
                if resolved_plan_id:
                    payload["plan_id"] = resolved_plan_id
                res = client.post(
                    f"{self.base_url}/api/v1/plans/refine",
                    json=payload,
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
                detail = _extract_error_detail(res, "Plan refinement failed")
                raise BackendHTTPError(detail, status_code=res.status_code, detail=detail)
        except httpx.ConnectError:
            from ai.workflow.refinement import refine_event_plan
            return refine_event_plan(current_plan, event_data, instruction)
        except httpx.RequestError as exc:
            raise BackendError(f"Communication error during plan refinement: {exc}") from exc

    def search_places(self, query: str, center: Optional[Tuple[float, float]] = None, limit: int = 8) -> List[Dict[str, Any]]:
        """Search nearby places via POST /api/maps/places."""
        payload = {"query": query, "limit": limit}
        if center:
            payload["center_lat"] = center[0]
            payload["center_lng"] = center[1]
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/maps/places", json=payload)
                if res.status_code == 200:
                    return res.json()
                raise MapsError(res.json().get("detail", "Google Places search failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.maps import search_places
            return search_places(query, center=center, limit=limit)

    def geocode_address(self, address: str) -> Dict[str, Any]:
        """Geocode origin address via POST /api/maps/geocode."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(f"{self.base_url}/api/maps/geocode", json={"address": address})
                if res.status_code == 200:
                    return res.json()
                raise MapsError(res.json().get("detail", "Geocoding failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.maps import geocode_address
            return geocode_address(address)

    def compute_route(self, origin: Dict[str, Any], destination: Dict[str, Any], travel_mode: str = "DRIVE") -> Dict[str, Any]:
        """Compute route distance & duration via POST /api/maps/route."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {"origin": origin, "destination": destination, "travel_mode": travel_mode}
                res = client.post(f"{self.base_url}/api/maps/route", json=payload)
                if res.status_code == 200:
                    return res.json()
                raise MapsError(res.json().get("detail", "Route calculation failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.maps import compute_route
            return compute_route(origin, destination, travel_mode)

    def generate_pdf(self, event: Dict[str, Any], plan: Dict[str, Any], budget: Dict[str, Any]) -> bytes:
        """Generate PDF via POST /api/pdf/generate."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                payload = {"event": event, "plan": plan, "budget": budget}
                res = client.post(f"{self.base_url}/api/pdf/generate", json=payload)
                if res.status_code == 200:
                    return res.content
                raise BackendError(res.json().get("detail", "PDF generation failed"))
        except (httpx.ConnectError, httpx.RequestError):
            from utils.pdf_generator import create_event_pdf
            return create_event_pdf(event, plan, budget)

    def get_saved_events(self, skip: int = 0, limit: int = 100) -> Dict[str, Any]:
        """Fetch saved events via GET /api/events with user isolation."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(
                    f"{self.base_url}/api/events",
                    params={"skip": skip, "limit": limit},
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                user_id = self.user.get("id") if self.user else None
                with SessionLocal() as db:
                    records = crud.get_events(db, skip=skip, limit=limit, user_id=user_id, include_unassigned=False)
                    total = crud.count_events(db, user_id=user_id, include_unassigned=False)
                    return {
                        "events": [
                            {
                                "id": r.id,
                                "name": r.name,
                                "type": r.type,
                                "location": r.location,
                                "date": r.date.isoformat() if hasattr(r.date, "isoformat") else str(r.date),
                                "guests": r.guests,
                                "budget": r.budget,
                                "currency": r.currency,
                                "created_at": r.created_at.isoformat() if hasattr(r.created_at, "isoformat") else str(r.created_at),
                            }
                            for r in records
                        ],
                        "total": total,
                    }
            except Exception:
                pass
        except Exception:
            pass
        return {"events": [], "total": 0}

    def get_event(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a specific event by ID including its plans via GET /api/events/{event_id}."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(f"{self.base_url}/api/events/{event_id}", headers=self.get_headers())
                if res.status_code == 200:
                    return res.json()
                return None
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    event = crud.get_event(db, event_id)
                    if not event:
                        return None
                    plans = crud.get_plans_by_event(db, event_id)
                    budgets = crud.get_budgets_by_event(db, event_id)
                    return {
                        "id": event.id,
                        "name": event.name,
                        "type": event.type,
                        "location": event.location,
                        "date": event.date.isoformat() if hasattr(event.date, "isoformat") else str(event.date),
                        "guests": event.guests,
                        "budget": event.budget,
                        "currency": event.currency,
                        "theme": event.theme,
                        "plans": [
                            {
                                "id": p.id,
                                "theme": p.theme,
                                "overview": p.overview,
                                "concept": p.concept,
                                "palette": p.palette,
                                "decoration": p.decoration,
                                "venue_guidance": p.venue_guidance,
                                "catering": p.catering,
                                "entertainment": p.entertainment,
                                "schedule": p.schedule,
                                "checklist": p.checklist,
                                "invitation": p.invitation,
                                "cost_estimates": p.cost_estimates,
                                "saving_tips": p.saving_tips,
                                "source": p.source,
                                "rag_sources": getattr(p, "rag_sources", []) or [],
                                "retrieved_chunks": getattr(p, "retrieved_chunks", []) or [],
                                "grounded_with_rag": bool(getattr(p, "grounded_with_rag", False)),
                                "raw_plan_data": getattr(p, "raw_plan_data", {}) or {},
                                "detailed_schedule": getattr(p, "detailed_schedule", []) or [],
                                "detailed_catering": getattr(p, "detailed_catering", {}) or {},
                                "detailed_decoration": getattr(p, "detailed_decoration", []) or {},
                                "scenarios": getattr(p, "scenarios", {}) or {},
                            }
                            for p in plans
                        ],
                        "budgets": [
                            {
                                "id": b.id,
                                "total_budget": b.total_budget,
                                "estimated_total": b.estimated_total,
                                "remaining": b.remaining,
                                "utilization_percent": b.utilization_percent,
                                "over_budget": b.over_budget,
                                "categories": b.categories,
                            }
                            for b in budgets
                        ],
                    }
            except Exception:
                pass
        except Exception:
            pass
        return None

    def save_event(self, event_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Save a new event record via POST /api/events with user isolation."""
        clean_event = {
            "name": event_data.get("name", ""),
            "type": event_data.get("type", "Birthday"),
            "location": event_data.get("location", ""),
            "date": event_data.get("date", ""),
            "guests": int(event_data.get("guests", 50)),
            "budget": float(event_data.get("budget", 100000.0)),
            "currency": event_data.get("currency", "₹"),
            "theme": event_data.get("theme", ""),
            "venue_type": event_data.get("venue_type", "Indoor"),
            "cuisine": event_data.get("cuisine", ""),
            "dietary": event_data.get("dietary", ""),
            "decoration_preferences": event_data.get("decoration_preferences", ""),
            "entertainment_preferences": event_data.get("entertainment_preferences", ""),
            "additional_instructions": event_data.get("additional_instructions", ""),
            "demo": event_data.get("demo", False),
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    f"{self.base_url}/api/events",
                    json=clean_event,
                    headers=self.get_headers(),
                )
                if res.status_code in (200, 201):
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    saved = crud.create_event(db, clean_event)
                    return {"id": saved.id, "name": saved.name}
            except Exception:
                pass
        except Exception:
            pass
        return None

    def update_event(self, event_id: str, event_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing event record via PUT /api/events/{event_id} with user isolation."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.put(
                    f"{self.base_url}/api/events/{event_id}",
                    json=event_data,
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    updated = crud.update_event(db, event_id, event_data)
                    if updated:
                        return {"id": updated.id, "name": updated.name}
            except Exception:
                pass
        except Exception:
            pass
        return None

    def delete_event(self, event_id: str) -> bool:
        """Delete an event and its associated plans via DELETE /api/events/{event_id} with user isolation."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.delete(
                    f"{self.base_url}/api/events/{event_id}",
                    headers=self.get_headers(),
                )
                return res.status_code == 200
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    return crud.delete_event(db, event_id)
            except Exception:
                pass
        except Exception:
            pass
        return False

    def save_plan(self, event_id: str, plan_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Save a generated plan to an event via POST /api/events/{event_id}/plans."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    f"{self.base_url}/api/events/{event_id}/plans",
                    json=plan_data,
                    headers=self.get_headers(),
                )
                if res.status_code in (200, 201):
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    saved_plan = crud.create_plan(db, event_id, plan_data)
                    return {"id": saved_plan.id, "event_id": event_id}
            except Exception:
                pass
        except Exception:
            pass
        return None

    # -------------------------------------------------------------------------
    # Checklist API methods (Phase 10)
    # -------------------------------------------------------------------------

    def get_checklists(self, event_id: str) -> Dict[str, Any]:
        """Retrieve checklist items and progress metrics for an event."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(
                    f"{self.base_url}/api/events/{event_id}/checklists",
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    items = crud.get_checklist_items(db, event_id)
                    total = len(items)
                    completed = sum(1 for it in items if it.status.lower() == "completed")
                    in_progress = sum(1 for it in items if it.status.lower() == "in progress")
                    pct = round((completed / total * 100.0), 1) if total > 0 else 0.0
                    return {
                        "total_tasks": total,
                        "completed_tasks": completed,
                        "in_progress_tasks": in_progress,
                        "pending_tasks": total - completed - in_progress,
                        "completion_percentage": pct,
                        "items": [
                            {
                                "id": it.id,
                                "event_id": it.event_id,
                                "task_name": it.task_name,
                                "description": it.description or "",
                                "priority": it.priority,
                                "deadline": it.deadline or "",
                                "status": it.status,
                                "responsible_person": it.responsible_person or "Event Lead",
                                "budget_category": it.budget_category or "General",
                            }
                            for it in items
                        ],
                    }
            except Exception:
                pass
        return {"total_tasks": 0, "completed_tasks": 0, "in_progress_tasks": 0, "pending_tasks": 0, "completion_percentage": 0.0, "items": []}

    def create_checklist_item(self, event_id: str, task_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Add a new checklist task."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    f"{self.base_url}/api/events/{event_id}/checklists",
                    json=task_data,
                    headers=self.get_headers(),
                )
                if res.status_code in (200, 201):
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    item = crud.create_checklist_item(db, event_id, task_data)
                    return {"id": item.id, "task_name": item.task_name, "status": item.status}
            except Exception:
                pass
        return None

    def update_checklist_item(self, event_id: str, item_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing checklist item status, deadline, or priority."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.patch(
                    f"{self.base_url}/api/events/{event_id}/checklists/{item_id}",
                    json=updates,
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    item = crud.update_checklist_item(db, item_id, updates)
                    if item:
                        return {"id": item.id, "status": item.status}
            except Exception:
                pass
        return None

    def delete_checklist_item(self, event_id: str, item_id: str) -> bool:
        """Delete a checklist item."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.delete(
                    f"{self.base_url}/api/events/{event_id}/checklists/{item_id}",
                    headers=self.get_headers(),
                )
                if res.status_code in (200, 204):
                    return True
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    return crud.delete_checklist_item(db, item_id)
            except Exception:
                pass
        return False


    # -------------------------------------------------------------------------
    # Budget Records Persistence
    # -------------------------------------------------------------------------

    def save_budget_record(self, event_id: str, budget_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Save a budget allocation record linked to an event."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(
                    f"{self.base_url}/api/events/{event_id}/budget",
                    json=budget_data,
                    headers=self.get_headers(),
                )
                if res.status_code in (200, 201):
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    saved = crud.create_budget_record(db, event_id, budget_data)
                    return {"id": saved.id, "event_id": event_id}
            except Exception:
                pass
        except Exception:
            pass
        return None

    def get_event_budgets(self, event_id: str) -> List[Dict[str, Any]]:
        """Retrieve budget records for an event."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.get(
                    f"{self.base_url}/api/events/{event_id}/budget",
                    headers=self.get_headers(),
                )
                if res.status_code == 200:
                    return res.json()
        except httpx.ConnectError:
            try:
                from database.session import SessionLocal
                from database import crud
                with SessionLocal() as db:
                    records = crud.get_budgets_by_event(db, event_id)
                    return [
                        {
                            "id": r.id,
                            "total_budget": r.total_budget,
                            "estimated_total": r.estimated_total,
                            "remaining": r.remaining,
                            "utilization_percent": r.utilization_percent,
                            "over_budget": r.over_budget,
                            "categories": r.categories,
                        }
                        for r in records
                    ]
            except Exception:
                pass
        except Exception:
            pass
        return []

    # -------------------------------------------------------------------------
    # RAG Knowledge Base Methods
    # -------------------------------------------------------------------------

    def get_rag_status(self) -> Dict[str, Any]:
        """Fetch ChromaDB collection health, chunk count, and stats."""
        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.get(f"{self.base_url}/api/rag/status")
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        # Resilient local fallback
        try:
            from rag.service import default_rag_service
            return default_rag_service.get_status()
        except Exception as exc:
            return {
                "status": "offline",
                "collection_name": "event_planner_knowledge",
                "total_chunks": 0,
                "total_documents": 0,
                "error": str(exc),
            }

    def search_rag(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """Perform semantic or resilient local search on the knowledge base."""
        payload = {"query": query, "category": category, "top_k": top_k}
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.post(f"{self.base_url}/api/rag/search", json=payload)
                if res.status_code == 200:
                    return res.json().get("results", [])
        except Exception:
            pass
        # Resilient local fallback
        try:
            from rag.service import default_rag_service
            return default_rag_service.search(query=query, category=category, top_k=top_k)
        except Exception:
            return []

    def download_rag_document(self, doc_id: str) -> Optional[Tuple[bytes, str, str]]:
        """Download raw original document bytes, filename, and mime type."""
        for endpoint in (
            f"{self.base_url}/api/v1/rag/documents/{doc_id}/download",
            f"{self.base_url}/api/rag/documents/{doc_id}/download",
        ):
            try:
                with httpx.Client(timeout=10.0) as client:
                    res = client.get(endpoint)
                    if res.status_code == 200:
                        content_disp = res.headers.get("content-disposition", "")
                        filename = f"{doc_id}.txt"
                        if "filename=" in content_disp:
                            filename = content_disp.split("filename=")[-1].strip('"\' ')
                        mime_type = res.headers.get("content-type", "application/octet-stream")
                        return res.content, filename, mime_type
            except Exception:
                pass

        # Resilient offline fallback directly from service
        try:
            from pathlib import Path
            from rag.service import default_rag_service
            file_info = default_rag_service.get_document_file(doc_id)
            if file_info and Path(file_info["path"]).is_file():
                raw_bytes = Path(file_info["path"]).read_bytes()
                return raw_bytes, file_info["filename"], file_info["media_type"]
            doc_content = default_rag_service.get_document_content(doc_id)
            if doc_content:
                text_bytes = doc_content["extracted_text"].encode("utf-8")
                fn = doc_content.get("filename", f"{doc_id}.txt")
                return text_bytes, fn, "text/plain; charset=utf-8"
        except Exception as exc:
            logger.warning("Local fallback download error: %s", exc)

        return None

    def get_rag_document_content(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Fetch reconstructed full text and metadata for a document."""
        for endpoint in (
            f"{self.base_url}/api/v1/rag/documents/{doc_id}/content",
            f"{self.base_url}/api/rag/documents/{doc_id}/content",
        ):
            try:
                with httpx.Client(timeout=5.0) as client:
                    res = client.get(endpoint)
                    if res.status_code == 200:
                        return res.json()
            except Exception:
                pass

        # Resilient local fallback
        try:
            from rag.service import default_rag_service
            return default_rag_service.get_document_content(doc_id)
        except Exception:
            return None


# Default singleton client instance
api_client = EventPlannerAPIClient()
