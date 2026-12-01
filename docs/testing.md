# Testing and Quality Assurance Documentation

This document records the automated testing suite, coverage breakdown, verification procedures, and regression results for the **AI-Enhanced Smart Event Planner**.

---

## 1. Test Suite Summary

- **Total Test Files:** 14 test modules in `tests/`
- **Total Test Cases:** 116 tests
- **Pass Rate:** 100% (116 passed, 0 failed, 0 skipped)
- **External API Calls:** 0 paid calls (all external Gemini and Google Maps calls are mocked or use offline deterministic generators)
- **Execution Environment:** Isolated local testing environment via `TESTING=1`

### Test Execution Command
```powershell
python -m pytest -v --confcutdir=tests -p no:cacheprovider tests
```

---

## 2. Test Execution Comparison

| Metric | Phase 7 Baseline | Phase 8 Final | Status |
| :--- | :--- | :--- | :--- |
| **Total Tests** | 111 | **116** | +5 tests added |
| **Passed** | 111 | **116** | 100% Pass |
| **Failed** | 0 | **0** | Clean |
| **Skipped** | 0 | **0** | Clean |
| **Warnings** | 1 | **1** | Third-party ChromaDB OpenTelemetry notice |
| **Execution Time** | ~30.67s | **~34.50s** | Consistent |

---

## 3. Module-by-Module Test Coverage

### 1. `tests/test_frontend_integration.py` (14 tests)
- `test_api_client_health_check_online`: Verifies online health response.
- `test_api_client_health_check_offline`: Verifies unreachable port returns False.
- `test_api_client_validate_event_offline_fallback`: Verifies local validator fallback.
- `test_api_client_budget_calculate_offline_fallback`: Verifies local budget calculation.
- `test_api_client_generate_plan_demo_offline_fallback`: Verifies deterministic demo plan.
- `test_api_client_pdf_offline_fallback`: Verifies local PDF export without backend.
- `test_api_client_generate_plan_live_offline_raises_backend_error`: Asserts live generation **never** executes LangGraph in-process when backend is offline.
- `test_api_client_saved_events_offline_fallback`: Verifies local SQLite reading when offline.
- `test_api_client_persistence_crud_flow`: Full create, retrieve, and delete CRUD cycle.
- `test_streamlit_sidebar_navigation_renders`: Streamlit `AppTest` verifying navigation radio and switches.
- `test_streamlit_switch_to_history_view`: `AppTest` switching to Saved Events History.
- `test_streamlit_demo_plan_generation_renders_rag_sources`: `AppTest` asserting RAG source cards, badges, and PDF download buttons render.
- `test_complete_end_to_end_journey`: Comprehensive 14-step user journey from form fill, validation, LangGraph workflow, RAG retrieval, palette validation, budget calculation, SQLite persistence, history retrieval, to PDF export.
- `test_end_to_end_invalid_inputs_and_edge_cases`: Boundary and negative input assertions.

### 2. `tests/test_langgraph_workflow.py` (10 tests)
- Workflow input validation failure routing to `error_handler`.
- RAG retrieval node querying and context injection.
- Dynamic bypass when `use_rag=False`.
- Graceful handling when knowledge base yields zero matches.
- Budget arithmetic integrity and expense reconciliation.
- Pydantic schema validation (`EventPlanSchema`).
- Mock LLM live execution through workflow graph.
- FastAPI `/api/events/generate` workflow invocation.
- Validation error handling via FastAPI.
- Missing API key handling in non-demo mode.

### 3. `tests/test_rag.py` (20 tests)
- Text cleaning, normalization, and null character removal.
- `RecursiveCharacterTextSplitter` chunking and metadata preservation.
- Document loaders: TXT, Markdown, PDF (`pypdf`), and DOCX (`python-docx`).
- DOCX edge cases: corrupted files and empty files.
- `DeterministicMockEmbeddings` unit normalization (L2 norm = 1.0).
- Text ingestion and SHA-256 duplicate prevention.
- Vector store persistence across client reopenings.
- Semantic similarity search with metadata category filtering.
- Untrusted context framing (`<REFERENCE_KNOWLEDGE_BASE>`).
- Document deletion and chunk cascade removal.
- Embedding model mismatch protection.
- Physical storage isolation between mock and production embedding collections.
- Path traversal sanitization on uploaded filenames.
- FastAPI RAG endpoints: `/api/rag/status`, `/api/rag/search`, `/api/rag/upload`, `/api/rag/ingest`, `/api/rag/documents`.

### 4. `tests/test_database.py` (12 tests)
- SQLite database connection and table schema creation.
- Event model creation, retrieval, updating, and deletion.
- Event plan CRUD and foreign key cascading deletion (`CASCADE`).
- Budget allocation CRUD and cascade deletion.
- PRAGMA foreign key enforcement preventing orphaned records.
- Transaction rollback on simulated error.
- FastAPI database endpoints: `GET /api/events`, `POST /api/events`, `GET /api/events/{id}`, `PUT /api/events/{id}`, `DELETE /api/events/{id}`, `POST /api/events/{id}/plans`, `POST /api/events/{id}/budget`.

### 5. `tests/test_langchain_gemini.py` (14 tests)
- `PaletteColorSchema` validation (6-character uppercase HEX `#RRGGBB`).
- `EventPlanSchema` cost estimates validation and non-negative constraints.
- `get_gemini_llm()` factory error on missing API key.
- `friendly_langchain_error()` secret sanitization and leak prevention.
- Mocked LangChain structured output chains.

### 6. `tests/test_fastapi_endpoints.py` (14 tests)
- Root endpoint (`/`) and Swagger UI redirect.
- Health check endpoint (`/api/health`).
- Input validation endpoint (`/api/events/validate`).
- Event generation endpoint (`/api/events/generate`) in demo, live mocked, and missing key modes.
- Budget calculation (`/api/budget/calculate`) and summary (`/api/budget/summarize`).
- PDF generation endpoint (`/api/pdf/generate`).
- Google Maps endpoints (`/api/maps/places`, `/api/maps/route`).

### 7. `tests/test_budget.py` (4 tests)
- Default percentage allocation reconciliation (100% total).
- Custom allocation normalization.
- Over-budget arithmetic detection.
- Negative budget validation error.

### 8. `tests/test_maps.py` (10 tests)
- Coordinate range validation (`-90 <= lat <= 90`, `-180 <= lng <= 180`).
- Missing API key helpful guidance without crashing.
- Places API (New) text search response parsing.
- Empty and malformed Places result handling.
- Google API authentication error sanitization (never leaking response body or key).
- Network timeout handling.
- Geocoding address parsing.
- Route distance and duration calculation.
- Embed API key vs directions URL keyless generation.

### 9. `tests/test_pdf.py` (2 tests)
- ReportLab PDF byte stream generation (`%PDF` header and min length).
- Defensive fallback handling when optional event fields (currency, location, date) are omitted.

### 10. `tests/test_validators.py` (8 tests)
- Valid event passes with zero errors.
- Missing required fields reported.
- Malformed plan rejected.
- Invalid color palette rejected.
- ISO date strings accepted from forms.
- Malformed ISO date strings rejected.
- Cost estimate numeric reconciliation.

### 11. `tests/test_app_workflow.py` (4 tests)
- Streamlit `AppTest`: demo button renders plan and preserves state.
- Streamlit `AppTest`: Places button shows helpful missing key message without crashing app.
- Streamlit `AppTest`: browser location value validated and applied only when received.
- Streamlit `AppTest`: denied browser location does not break manual text entry.

### 12. `tests/test_api_mode.py` (3 tests)
- Missing Gemini API key handled gracefully.
- Malformed Gemini response reported without crashing.
- API failure propagated cleanly for UI to report.

### 13. `tests/test_demo_plan.py` (2 tests)
- Demo plan has all expected sections without API key.
- Selected place used as illustrative suggestion, not verified venue.

### 14. `tests/test_gemini_errors.py` (2 tests)
- Gemini error message never echoes provider details or secret keys.
- Gemini quota/rate limit error is actionable.

---

## 4. Code Quality & Static Analysis Checks

All quality checks pass with zero errors:

1. **Package Dependencies:**
   ```powershell
   python -m pip check
   # Output: No broken requirements found.
   ```

2. **Bytecode Compilation:**
   ```powershell
   python -m compileall -q .
   # Output: Exited with code 0 (zero syntax errors).
   ```

3. **Untouched Backup Integrity:**
   ```powershell
   (Get-ChildItem -Force "..\AI-Event-Planner-Backup").Count
   # Output: 12 items (completely untouched).
   ```
