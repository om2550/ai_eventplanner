# API Reference — AI Event Planner Backend

The FastAPI backend exposes RESTful endpoints mounted under both `/api` and `/api/v1`. Interactive Swagger documentation is available at `http://127.0.0.1:8000/docs` and ReDoc at `http://127.0.0.1:8000/redoc`.

---

## 1. Health & Root

### `GET /`
Returns basic welcome information, application version, and API documentation links.
- **Response `200 OK`**:
  ```json
  {
    "message": "Welcome to AI Event Planner API",
    "version": "1.0.0",
    "docs": "/docs",
    "health": "/api/health"
  }
  ```

### `GET /api/health`
Health check endpoint reporting backend availability and system status.
- **Response `200 OK`**:
  ```json
  {
    "status": "healthy",
    "app": "AI Event Planner API",
    "version": "1.0.0"
  }
  ```

---

## 2. Event Management & Validation

### `POST /api/events/validate`
Validates event input fields for name, type, date, guests, and positive budget.
- **Request Body**:
  ```json
  {
    "name": "Sarah's 30th Birthday",
    "type": "Birthday",
    "location": "Mumbai",
    "date": "2030-06-15",
    "guests": 50,
    "budget": 100000.0,
    "currency": "₹"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "valid": true,
    "errors": []
  }
  ```

### `POST /api/events/generate`
Invokes the **LangGraph multi-step planning workflow** grounded with RAG context.
- **Query Parameters:**
  - `use_rag` (bool, default: `true`): Enable/disable RAG retrieval.
  - `save_to_db` (bool, default: `false`): Automatically persist plan to SQLite.
  - `event_id` (str, optional): Target event ID if saving to database.
- **Request Body (`EventBase`)**:
  ```json
  {
    "name": "Sarah's 30th Birthday",
    "type": "Birthday",
    "location": "Mumbai",
    "date": "2030-06-15",
    "guests": 50,
    "budget": 100000.0,
    "currency": "₹",
    "theme": "Sunset Boho Chic",
    "venue_type": "Outdoor Garden",
    "cuisine": "Continental & Finger Food",
    "demo": false
  }
  ```
- **Response `200 OK` (`EventPlanResponse`)**:
  ```json
  {
    "overview": ["A vibrant Sunset Boho Chic celebration for Sarah's 30th Birthday..."],
    "theme": "Sunset Boho Chic",
    "concept": ["Lush pampas grass, warm fairy lights, and relaxed floor seating lounges."],
    "palette": [
      {"name": "Terracotta", "hex": "#E07A5F"},
      {"name": "Warm Sand", "hex": "#F4F1DE"}
    ],
    "decoration": ["Macramé backdrops, low wooden pallet tables, fairy light canopy."],
    "venue_guidance": ["Outdoor lawn with shaded tenting and level power access."],
    "catering": ["Live grazing tables and artisanal mocktail stations."],
    "entertainment": ["Acoustic guitarist and polaroid guestbook booth."],
    "schedule": ["5:00 PM — Guest Arrival", "6:30 PM — Cake Cutting", "8:00 PM — Dinner"],
    "checklist": ["Book garden venue", "Confirm acoustic musician", "Order florals"],
    "invitation": "Join us under the sunset to celebrate Sarah's 30th birthday!",
    "cost_estimates": {"Venue": 25000.0, "Catering": 40000.0, "Decoration": 20000.0},
    "saving_tips": ["Utilize seasonal local blooms for centerpieces."],
    "source": "live",
    "rag_sources": ["decor_and_theme_guide.txt", "catering_and_menu_guide.txt"],
    "grounded_with_rag": true
  }
  ```

### `GET /api/events`
Retrieve paginated list of saved events from SQLite database.
- **Query Parameters:** `skip` (default: 0), `limit` (default: 100).
- **Response `200 OK`**:
  ```json
  {
    "events": [
      {
        "id": "e9b2a758-c98b-4b15-9c59-b1d551ec94ba",
        "name": "Sarah's 30th Birthday",
        "type": "Birthday",
        "location": "Mumbai",
        "date": "2030-06-15",
        "guests": 50,
        "budget": 100000.0,
        "currency": "₹",
        "created_at": "2026-11-24T00:00:00"
      }
    ],
    "total": 1
  }
  ```

### `POST /api/events`
Create a new event record in SQLite database.
- **Response `201 Created`**: Returns created `EventInDB` object.

### `GET /api/events/{event_id}`
Retrieve event details including nested plans and budget records.
- **Response `200 OK`**: Full `EventWithDetails` object.

### `PUT /api/events/{event_id}`
Update editable fields of an existing event.
- **Response `200 OK`**: Updated `EventInDB` object.

### `DELETE /api/events/{event_id}`
Delete an event record and cascade-delete all associated plans and budget records.
- **Response `200 OK`**: `{"status": "deleted", "id": "..."}`.

---

## 3. Plan Management

### `POST /api/events/{event_id}/plans`
Persist a generated plan associated with an event.
- **Response `201 Created`**: Returns saved `EventPlanInDB`.

### `GET /api/events/{event_id}/plans`
List all plans saved for a specific event.

### `GET /api/plans/{plan_id}`
Retrieve a specific plan by its unique ID.

### `PUT /api/plans/{plan_id}`
Update editable fields of an event plan (theme, overview, schedule, checklist).

### `DELETE /api/plans/{plan_id}`
Delete a specific event plan.

### `POST /api/plans/demo`
Generate a deterministic demo plan without database persistence.

---

## 4. Budget Calculations

### `POST /api/budget/calculate`
Calculates deterministic percentage-based budget allocations.
- **Request Body**:
  ```json
  {
    "total_budget": 100000.0,
    "allocations": {
      "Venue & Equipment": 25.0,
      "Food & Catering": 35.0,
      "Decor & Ambience": 15.0,
      "Entertainment & Media": 15.0,
      "Contingency Reserve": 10.0
    }
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "total_budget": 100000.0,
    "estimated_total": 100000.0,
    "remaining": 0.0,
    "utilization_percent": 100.0,
    "over_budget": false,
    "categories": {
      "Venue & Equipment": 25000.0,
      "Food & Catering": 35000.0,
      "Decor & Ambience": 15000.0,
      "Entertainment & Media": 15000.0,
      "Contingency Reserve": 10000.0
    }
  }
  ```

### `POST /api/budget/summarize`
Reconciles customized category expense estimates against the total budget.
- **Request Body**:
  ```json
  {
    "total_budget": 100000.0,
    "estimates": {"Venue": 30000.0, "Catering": 40000.0, "Decor": 20000.0}
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "total_budget": 100000.0,
    "estimated_total": 90000.0,
    "remaining": 10000.0,
    "utilization_percent": 90.0,
    "over_budget": false,
    "categories": {"Venue": 30000.0, "Catering": 40000.0, "Decor": 20000.0}
  }
  ```

---

## 5. Google Maps Platform Proxy

### `POST /api/maps/places`
Text search for nearby venues and banquet spaces using Google Places API (New).
- **Request Body**:
  ```json
  {
    "query": "banquet halls near Pune",
    "center_lat": 18.5204,
    "center_lng": 73.8567,
    "limit": 6
  }
  ```
- **Response `200 OK`**: Array of venue objects with address, rating, coordinates, and Google Maps URL.

### `POST /api/maps/geocode`
Geocodes an address string to latitude/longitude coordinates.

### `POST /api/maps/route`
Computes driving distance in meters and travel duration in seconds between two coordinates.

---

## 6. PDF Export

### `POST /api/pdf/generate`
Generates a downloadable, styled ReportLab PDF event plan.
- **Request Body**: JSON containing `event`, `plan`, and `budget` objects.
- **Response `200 OK`**:
  - `Content-Type`: `application/pdf`
  - Body: Binary PDF stream starting with `%PDF`.

---

## 7. RAG Knowledge Base

### `GET /api/rag/status`
Returns collection health, embedding model identifier, and total ingested chunks.
- **Response `200 OK`**:
  ```json
  {
    "status": "healthy",
    "collection_name": "event_planner_knowledge",
    "embedding_model": "gemini-embedding-2",
    "dimension": 3072,
    "is_mock": false,
    "total_chunks": 42
  }
  ```

### `POST /api/rag/search`
Performs semantic similarity retrieval with optional category filtering.
- **Request Body**:
  ```json
  {
    "query": "acoustic criteria for speech in banquet halls",
    "category": "venue_information",
    "top_k": 3
  }
  ```

### `POST /api/rag/ingest`
Ingests a single text snippet with category tag into ChromaDB.

### `POST /api/rag/upload`
Uploads a document file (.txt, .md, .pdf, or .docx) via `multipart/form-data`.
