# AI-Enhanced Smart Event Planner

A production-hardened, full-stack **AI Event Planning platform** built with **FastAPI**, **Streamlit**, **Google Gemini**, **LangChain + LangGraph (6-Agent Supervisor–Worker Architecture)**, **ChromaDB RAG**, **SQLite (WAL mode)**, **Google Maps Platform**, and **ReportLab PDF generation**.

---

## Key Capabilities

### 1. Six-Agent LangGraph Supervisor–Worker Architecture (`ai/`)
- **Event Supervisor Agent**: Plans delegation, reviews specialist drafts, triggers bounded revisions, and synthesizes the final structured plan.
- **5 Domain Specialist Agents**:
  1. **Theme & Decoration Agent** (`ai/agents/theme_agent.py`)
  2. **Venue & Destination Agent** (`ai/agents/venue_agent.py`)
  3. **Catering & Hospitality Agent** (`ai/agents/catering_agent.py`)
  4. **Budget Management Agent** (`ai/agents/budget_agent.py`)
  5. **Schedule & Timeline Agent** (`ai/agents/schedule_agent.py`)
- **Provenance & Fallback Transparency**: Tracks every agent's execution state (`live`, `fallback`, `failed`) so overall output source is accurately reported as `live`, `partial_fallback`, or `fallback`—never disguising fallback text as genuine live Gemini output.

### 2. Knowledge-Grounded Planning with ChromaDB RAG (`rag/`)
- Curated event-planning playbooks in `data/rag_documents/` are embedded via Gemini embeddings and persisted in ChromaDB (`data/chroma`).
- Supports authenticated document upload, indexing, semantic retrieval, and safe document deletion (`rag/service.py`, `backend/api/v1/endpoints/rag.py`).

### 3. Google Maps Venue Discovery & Route Intelligence (`utils/maps.py`)
- Server-side integration with **Places API (New)**, **Geocoding API**, and **Routes API** (`GOOGLE_MAPS_API_KEY`).
- Optional browser-restricted embed view (`GOOGLE_MAPS_BROWSER_KEY`) with graceful degradation when omitted.
- Computes distance-based suitability heuristics, travel modes, and route details.

### 4. Security, Isolation & Production Reliability
- **Authentication & Authorization**: JWT Bearer authentication (`bcrypt` password hashing), out-of-band SHA-256 hashed password-reset tokens over SMTP (`auth.py`), and strict owner-scoped authorization across events, plans, checklists, budgets, and RAG administration.
- **Rate Limiting & Headers**: Per-client IP rate limiting (`429 Too Many Requests`), security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Strict-Transport-Security` in prod), secret-sanitized structured logging (`backend/core/logging_config.py`), and global `500` error masking.
- **WAL-Safe SQLite Persistence & Backups**: WAL journal mode + busy timeout (`database/session.py`) and consistent hot backup/verify/restore CLI (`database/backup.py`).
- **In-Memory PDF Export**: ReportLab event-plan PDFs rendered cleanly via `BytesIO` (`utils/pdf_generator.py`).

---

## Project Layout

- `main.py` & `frontend/` — Streamlit UI and typed FastAPI client (`frontend/api_client.py`)
- `backend/` — FastAPI app (`backend/main.py`), settings/logging/rate-limit/security (`backend/core/`), v1 API routers (`backend/api/v1/endpoints/`), and Pydantic schemas (`backend/schemas/`)
- `ai/` — LangGraph workflow (`ai/workflow.py`), Gemini client (`ai/llm.py`), shared state (`ai/state.py`), and 6 specialized agents (`ai/agents/`)
- `rag/` — ChromaDB service, chunking, and configuration (`rag/`)
- `database/` — SQLAlchemy ORM models, WAL session, CRUD operations, and WAL-safe backup utility (`database/backup.py`)
- `utils/` — Google Maps integration, budget calculator, ReportLab PDF export, and validators
- `tests/` — Pytest regression, security, reliability, and production-readiness test suites
- `DEPLOYMENT.md` — Complete production deployment, security, backup, and scaling guide

---

## Quick Start (Local Development)

1. **Create and activate a virtual environment, then install dependencies:**
   ```bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Fill in `GEMINI_API_KEY` (and optionally `GOOGLE_MAPS_API_KEY` / `GOOGLE_MAPS_BROWSER_KEY`).

3. **Start the FastAPI backend:**
   ```bash
   python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```

4. **Start the Streamlit frontend:**
   ```bash
   streamlit run main.py --server.port 8501 --server.headless true
   ```

5. **Run the test suite:**
   ```bash
   # Linux/macOS:
   TESTING=1 PYTHONPATH=. pytest tests/ -v
   # Windows PowerShell:
   $env:TESTING="1"; $env:PYTHONPATH="."; pytest tests/ -v
   ```

---

## Main Backend API Endpoints

- **Health**: `GET /api/v1/health` (and `/api/health`) — app metadata + SQLite/ChromaDB readiness
- **Auth**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`, `POST /api/v1/auth/change-password`
- **Events**: `GET/POST /api/v1/events`, `GET/PUT/DELETE /api/v1/events/{event_id}`
- **Event Planning (6-Agent AI)**: `POST /api/v1/events/generate`, `GET/PUT/DELETE /api/v1/plans/{plan_id}`, `POST /api/v1/plans/refine`, `POST /api/v1/pdf/generate`
- **Checklists**: `GET/POST /api/v1/events/{event_id}/checklists`, `PATCH/DELETE /api/v1/events/{event_id}/checklists/{item_id}`
- **Budgets**: `POST /api/v1/budget/calculate`, `/api/v1/budget/advanced`, `/api/v1/budget/scenarios`, `/api/v1/budget/compare`, `POST/GET /api/v1/events/{event_id}/budget`
- **Google Maps**: `POST /api/v1/maps/places`, `/api/v1/maps/geocode`, `/api/v1/maps/route`, `/api/v1/maps/suitability`, `/api/v1/maps/nearby-amenities`
- **RAG Knowledge Base**: `GET /api/v1/rag/status`, `POST /api/v1/rag/search`, `POST /api/v1/rag/ingest`, `POST /api/v1/rag/upload`, `GET /api/v1/rag/documents`, `DELETE /api/v1/rag/documents/{document_id}`

For production deployment instructions, TLS/reverse proxy setup, Google Maps restrictions, persistent volumes, and WAL-safe backup recovery, see [DEPLOYMENT.md](DEPLOYMENT.md).
