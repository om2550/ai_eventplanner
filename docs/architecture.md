# System Architecture — AI-Enhanced Smart Event Planner

This document provides a comprehensive technical breakdown of the architecture, components, data flows, and design principles governing the **AI Event Planner**.

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Streamlit)"]
        UI["Streamlit Web App (main.py)<br/>Port: 8501"]
        Nav["Sidebar Navigation & Health Badge"]
        LocComp["Opt-In Browser Geolocation"]
        APIClient["EventPlannerAPIClient (frontend/api_client.py)"]
        UI --> Nav
        UI --> LocComp
        UI --> APIClient
    end

    subgraph Backend["API & Orchestration Layer (FastAPI)"]
        Server["FastAPI Server (backend/main.py)<br/>Port: 8000"]
        Router["Master Router (/api & /api/v1)"]
        AuthMiddleware["CORS & Error Handlers"]
        APIClient -->|HTTP / JSON REST| Server
        Server --> AuthMiddleware
        AuthMiddleware --> Router
    end

    subgraph Workflow["AI & Workflow Layer (LangGraph & LangChain)"]
        Graph["LangGraph Workflow (ai/workflow/graph.py)"]
        Nodes["Workflow Nodes (ai/workflow/nodes.py)<br/>• validate_input<br/>• requirement_analysis<br/>• rag_retrieval<br/>• theme_and_palette<br/>• venue_catering_decor<br/>• schedule_and_checklist<br/>• budget_calculation<br/>• final_plan_assembly"]
        LLM["Google Gemini (ChatGoogleGenerativeAI)"]
        Router -->|POST /api/events/generate| Graph
        Graph --> Nodes
        Nodes -->|Structured Pydantic Output| LLM
    end

    subgraph Knowledge["Retrieval-Augmented Generation (RAG)"]
        RagSvc["RagService (rag/service.py)"]
        ChromaStore["ChromaDB Vector Store (data/chroma/)"]
        EmbModel["Gemini Embedding 2 / Mock Embeddings"]
        Nodes -->|Domain Query| RagSvc
        RagSvc --> EmbModel
        EmbModel --> ChromaStore
    end

    subgraph Storage["Persistence Layer (SQLite & SQLAlchemy)"]
        DBSession["SQLAlchemy 2.x Session (database/session.py)"]
        DBModels["Models: Event, EventPlan, BudgetRecord"]
        SQLiteDB[("SQLite Database (data/event_planner.db)")]
        Router --> DBSession
        DBSession --> DBModels
        DBModels --> SQLiteDB
    end

    subgraph External["External Services & Generators"]
        GMaps["Google Maps API (Places, Geocoding, Routes)"]
        PDFGen["ReportLab PDF Generator (utils/pdf_generator.py)"]
        Router -->|Places / Routes| GMaps
        Router -->|PDF Export| PDFGen
    end
```

---

## 2. Core Architectural Principles

1. **Decoupled Frontend & Backend:**
   - Streamlit handles UI rendering, user input, session state, and reactive badges.
   - FastAPI handles business logic, AI orchestration, database queries, and external APIs.
   - Streamlit communicates with FastAPI strictly via HTTP through `EventPlannerAPIClient`.

2. **No Silent Frontend AI Execution:**
   - When the backend is offline, the frontend **never** runs LangGraph or Gemini in-process.
   - A clear error message directs the user to start the FastAPI server.
   - Deterministic demo mode operates safely without calling external APIs or leaking invalid states.

3. **Deterministic Arithmetic:**
   - Gemini is never used for arithmetic calculations.
   - Budget calculations are computed deterministically via `utils/budget.py` and validated against Pydantic schemas.

4. **Untrusted RAG Context Isolation:**
   - All retrieved documents from ChromaDB are formatted with strict XML containment (`<REFERENCE_KNOWLEDGE_BASE>`) and framed as untrusted domain reference material to prevent prompt injection.

5. **Strict Persistence & Cascading Deletion:**
   - SQLite foreign keys are enforced at runtime via `PRAGMA foreign_keys=ON`.
   - Deleting an event cascades automatically to associated plans and budget records without orphaned rows.

---

## 3. Component Details

### A. Frontend Layer
- **`main.py`**: Streamlit application with responsive layout, sidebar navigation ("Plan New Event" vs "Saved Events History"), real-time FastAPI connection badge (`🟢 FastAPI Online` / `🔴 FastAPI Offline`), input form with instant validation, tabbed plan results, RAG source citations, and PDF downloads.
- **`frontend/api_client.py`**: Resilient HTTP client wrapping `httpx`. Contains methods for health checks, input validation, budget calculation, plan generation, Google Maps proxying, PDF export, and database CRUD.
- **`frontend/location_component/`**: Custom HTML5 geolocation component that requests browser coordinates only upon explicit user consent.

### B. Backend API Layer (`backend/`)
- **`backend/main.py`**: FastAPI entrypoint with lifespan startup tasks (SQLite table verification and automatic RAG knowledge seeding), CORS configuration for local loopback origins (`localhost:8501`, `127.0.0.1:8501`), and centralized error handlers.
- **`backend/api/v1/router.py`**: Routes mounted at both `/api` and `/api/v1` for versioning compatibility:
  - `/api/health`: Health status and application version.
  - `/api/events`: Event CRUD, validation, and LangGraph generation.
  - `/api/budget`: Deterministic allocation calculation and estimate summaries.
  - `/api/plans`: Plan retrieval, demo plan generation, updates, and deletion.
  - `/api/maps`: Google Places text search, Geocoding, and Route calculations.
  - `/api/pdf`: ReportLab PDF generation endpoint.
  - `/api/rag`: Knowledge base upload, plain-text ingestion, semantic search, and document management.
- **`backend/schemas/`**: Pydantic models ensuring strict request/response type validation.

### C. Multi-Step AI Workflow (`ai/workflow/`)
Coordinated through **LangGraph** with conditional routing:
1. **`validate_input`**: Validates event details (required fields, positive budget, guest count). If invalid, conditionally routes to `error_handler`.
2. **`requirement_analysis`**: Categorizes event scale (intimate, medium, large_gala) and generates 6 domain-targeted search queries.
3. **`rag_retrieval`**: If `use_rag=True`, queries ChromaDB for relevant standards. If `use_rag=False`, conditionally skips retrieval.
4. **`theme_and_palette`**: Synthesizes creative concept and extracts color palette, enforcing valid 6-character HEX codes (`#[0-9A-Fa-f]{6}`).
5. **`venue_catering_decor`**: Grounded recommendations for venue setup, catering menu, and decor styling.
6. **`schedule_and_checklist`**: Run-of-show timeline, preparation checklist, and custom invitation copy.
7. **`budget_calculation`**: Pure Python budget allocation and expense reconciliation.
8. **`final_plan_assembly`**: Validates assembled plan against `EventPlanSchema` and attaches RAG attribution metadata.
9. **`error_handler`**: Captures validation or API errors into a graceful, non-crashing final state.

### D. RAG & Vector Storage (`rag/`)
- **Document Loaders (`rag/loader.py`)**: Supports PDF (`pypdf`), DOCX (`python-docx`), Markdown, and plain text.
- **Chunking (`rag/splitter.py`)**: `RecursiveCharacterTextSplitter` with chunk size of 500 characters and 50 character overlap, preserving metadata.
- **Embeddings (`rag/embeddings.py`)**:
  - Production: `gemini-embedding-2` via `GoogleGenerativeAIEmbeddings` (3072 dimensions).
  - Test/Demo: `DeterministicMockEmbeddings` (unit-normalized vectors from SHA-256 digests) requiring zero API keys or network calls.
- **Vector Database (`rag/vectorstore.py`)**: Persistent ChromaDB instances stored at `data/chroma/`. Enforces strict physical isolation between mock and production embedding collections to prevent dimensional mismatch.

### E. Persistence Layer (`database/`)
- **Database Engine**: Local SQLite (`data/event_planner.db`).
- **ORM**: SQLAlchemy 2.0 declarative mappings.
- **Models**:
  - `EventModel`: Event name, type, location, date, guest count, budget, currency, preferences, timestamps.
  - `EventPlanModel`: Linked plan with overview, theme, concept, palette, decor, venue guidance, catering, entertainment, schedule, checklist, invitation, cost estimates, saving tips, and source.
  - `BudgetAllocationModel`: Linked budget breakdown, utilization percentage, overrun status, and category allocations.
- **Transaction Safety**: All CRUD functions (`database/crud.py`) utilize explicit session management with automatic rollbacks upon failure.
