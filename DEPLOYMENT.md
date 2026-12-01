# Production Deployment Guide — AI-Enhanced Smart Event Planner

This document covers production architecture, environment configuration, security hardening, persistent storage, Google Maps key restrictions, WAL-safe SQLite backup/recovery, logging, and health monitoring.

---

## 1. Recommended Deployment Architecture

### Recommended Topology (Single-Node Persistent Storage + Reverse Proxy)
Because the application uses **SQLite (WAL mode)**, **embedded ChromaDB**, and a **local RAG document store**, the safest immediate production architecture without a database rewrite is:

1. **Managed VPS or Container Host with Persistent Block Storage** (e.g., AWS EC2 + EBS, DigitalOcean Droplet + Volume, Render Persistent Disk, Fly.io Volume, or Azure VM):
   - **TLS Reverse Proxy (Nginx / Caddy / Cloud Load Balancer)**: Terminates HTTPS (`443`), forwards `/api/*` (or a dedicated backend domain such as `https://api.example.com`) to **FastAPI (`uvicorn`)**, and forwards `/` to **Streamlit**.
   - **FastAPI Backend Service (`backend.main:app`)**: Stateless JWT Bearer auth, LangGraph 6-agent Supervisor–Worker orchestration, Google Gemini calls, ChromaDB RAG, Google Maps server calls, ReportLab in-memory PDF generation, and SQLite WAL persistence.
   - **Streamlit Frontend Service (`main.py`)**: Communicates with FastAPI exclusively via `BACKEND_API_URL` (`frontend/api_client.py`) and attaches `Authorization: Bearer <token>` headers when authenticated.
2. **Split-Host Option (Streamlit Host + Separate FastAPI Backend Host)**:
   - Supported natively via `BACKEND_API_URL` on the Streamlit side and `ALLOWED_ORIGINS` on FastAPI.
   - **Important:** When splitting frontend and backend across separate origins or hosts, use HTTPS for both services and place the FastAPI service + persistent disk together so SQLite, ChromaDB, uploaded RAG documents, backups, and logs remain co-located and durable.

### Scaling Trade-Off & Future PostgreSQL Path
- Embedded SQLite + local ChromaDB cannot be safely shared across multiple concurrent backend container replicas over network filesystems (`NFS`/`EFS`).
- If you later need **multi-replica horizontal scaling**, migrate persistence to **PostgreSQL** (with SQLAlchemy URL swap + migrations), move **ChromaDB** to client/server mode (or a managed vector database), and store uploaded RAG files in **object storage (S3/GCS)**.
- **Do not migrate SQLite to PostgreSQL or alter existing tables automatically without explicit planning and backup verification.**

---

## 2. Environment Variables & Production Validation

Copy `.env.example` to `.env` (or configure secrets in your secret manager). **Never commit `.env` or log secret values.**

When `APP_ENV=production` (`backend/core/config.py`):
- `JWT_SECRET` is **mandatory**, must be at least **32 characters**, and cannot match known development/example values; otherwise startup fails fast (`RuntimeError`).
- Swagger UI (`/docs`), ReDoc (`/redoc`), and `/openapi.json` are **disabled automatically** unless `ENABLE_API_DOCS=true`.
- FastAPI adds `Strict-Transport-Security: max-age=31536000; includeSubDomains` plus `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store` on auth routes.
- Unhandled FastAPI exceptions return generic HTTP `500` JSON (`{"detail": "Internal server error. Please try again later."}`) without exposing stack traces.

### Required & Configurable Variables

| Variable | Dev Default | Production Requirement |
| --- | --- | --- |
| `APP_ENV` | `development` | Set to `production` |
| `ENABLE_API_DOCS` | `false` | Leave `false` in production unless internal docs access is needed |
| `JWT_SECRET` | _(auto dev only)_ | **Required**, random `>= 32` chars (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `JWT_EXPIRE_MINUTES` | `10080` | Token TTL in minutes |
| `ALLOWED_ORIGINS` | `http://localhost:8501,http://127.0.0.1:8501` | Exact comma-separated frontend origins (e.g. `https://app.example.com`) |
| `BACKEND_API_URL` | `http://127.0.0.1:8000` | Public/internal HTTPS URL reachable by the Streamlit server |
| `GEMINI_API_KEY` | _(required for live AI)_ | Server-side Google AI Studio / Gemini API key |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Override without code edits if model availability changes |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-2` | Embedding model for ChromaDB RAG |
| `GOOGLE_MAPS_API_KEY` | _(optional)_ | Server-side restricted Maps key (Places New, Geocoding, Routes) |
| `GOOGLE_MAPS_BROWSER_KEY` | _(optional)_ | Browser HTTP-referrer-restricted key for Maps Embed iframe |
| `DATABASE_URL` | `sqlite:///./data/event_planner.db` | Persistent SQLite file path |
| `CHROMA_PERSIST_DIRECTORY` | `data/chroma` | Persistent ChromaDB directory |
| `RAG_DOCUMENTS_DIR` | `data/rag_documents` | Persistent uploaded/curated RAG documents directory |
| `LOG_DIR` | `data/logs` | Persistent rotating log directory |
| `LOG_LEVEL` | `INFO` | `INFO` or `WARNING` in prod (`DEBUG` only temporarily) |
| `BACKUP_DIR` | `data/backups` | Restricted backup destination directory |
| `SMTP_*` / `SMTP_USER` / `PASSWORD_RESET_URL_BASE` | empty / unset | Configure authenticated SMTP server & public frontend reset URL (legacy aliases `SMTP_USERNAME` and `PASSWORD_RESET_BASE_URL` also accepted) |

---

## 3. Google Maps API Enablement & Key Restrictions

1. **Server-Side Key (`GOOGLE_MAPS_API_KEY`)**:
   - Used only by FastAPI (`utils/maps.py`) for venue search, geocoding, and route metrics.
   - In Google Cloud Console, enable:
     - **Places API (New)** (`places.googleapis.com`)
     - **Geocoding API**
     - **Routes API** (`routes.googleapis.com`)
   - Restrict by **Backend Server IP address** and limit to those three APIs only.
2. **Browser Embed Key (`GOOGLE_MAPS_BROWSER_KEY`, optional)**:
   - Used only for the embedded map iframe URL (`maps_embed_url`).
   - Enable **Maps Embed API** and restrict by **HTTP referrers** matching your Streamlit domain (`https://app.example.com/*`).
   - **Graceful Degradation**: If `GOOGLE_MAPS_BROWSER_KEY` is unset, `maps_embed_url()` returns `None` and Streamlit displays a warning plus standard external Google Maps search/directions links instead of failing.

---

## 4. Persistent Storage Requirements

Relative storage paths in `config.py`, `rag/config.py`, and `database/session.py` are anchored to the repository root (`PROJECT_ROOT`), so starting services from a supervisor or different working directory still resolves consistently.

Persist the entire `data/` volume across restarts/redeployments (never mount `/tmp` for stateful data):

- **SQLite Database**: `DATABASE_URL` (default `data/event_planner.db`, including `-wal` and `-shm` sidecars)
- **ChromaDB Vector Index**: `CHROMA_PERSIST_DIRECTORY` (default `data/chroma`)
- **Uploaded RAG Documents**: `RAG_DOCUMENTS_DIR` (default `data/rag_documents`)
- **Application Logs**: `LOG_DIR` (default `data/logs/app.log`, rotating at 5 MB x 5 files)
- **Database Backups**: `BACKUP_DIR` (default `data/backups`, ideally copied off-instance)
- **ReportLab PDF Exports**: Generated strictly in-memory (`io.BytesIO` in `utils/pdf_generator.py`) and returned over HTTP without writing temp files to disk.

---

## 5. WAL-Safe SQLite Backup & Recovery

SQLite runs with `journal_mode=WAL` and `busy_timeout=5000` (`database/session.py`). Do **not** copy `.db` files directly with `cp` while the backend is running, as uncommitted WAL frames may be missed. Use `database/backup.py`, which calls `sqlite3.Connection.backup()` and verifies `PRAGMA integrity_check`.

### Create a Hot Consistent Backup
```bash
python -m database.backup backup --label prod
```
This writes a timestamped `.db` file and a matching `.db.sha256` checksum into `BACKUP_DIR` (default `data/backups`) with owner-restricted permissions (`0700` dir / `0600` files on POSIX) without modifying live records.

### Verify an Existing Backup
```bash
python -m database.backup verify data/backups/event_planner_prod_20261201T120000Z.db
```

### Restore Procedure (Disaster Recovery)
1. **Stop writers first** (stop the `uvicorn` FastAPI process so no open SQLite WAL handles remain).
2. **Verify integrity & checksum**:
   ```bash
   python -m database.backup verify data/backups/<backup-file>.db
   ```
3. **Restore atomically** (automatically captures a `pre-restore-safety` backup of the existing file first):
   ```bash
   python -m database.backup restore data/backups/<backup-file>.db --yes
   ```
4. **Restart FastAPI** and verify `GET /api/v1/health`.

### Scheduled Backups & Off-Host Replication
Ready-to-install automation templates are provided under `deploy/`:
- Script: `deploy/scripts/backup_and_replicate.sh` (creates a WAL-safe backup via `python -m database.backup backup`, runs `verify`, prunes backups older than `RETENTION_DAYS=30`, and includes ready-to-enable encrypted `aws s3 cp --sse AES256` / `rclone copy` off-host replication commands).
- Cron schedule: `deploy/cron/ai-event-planner-backup.cron` (runs every 6 hours at `0 */6 * * *` logging to `data/logs/backup.log`).

### Protecting Backups
- Never store backups under `RAG_DOCUMENTS_DIR` or any static/web-exposed folder.
- Keep host filesystem permissions restricted (`0700`/`0600`) and replicate backups periodically to encrypted off-server storage (e.g. private S3/GCS bucket).

---

## 6. Startup Commands, Reverse Proxy & Systemd Setup

### Production Environment Setup
1. Copy `.env.production.example` to `.env` on the production host and restrict permissions (`chmod 600 .env`).
2. Generate `JWT_SECRET`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Set `BACKEND_API_URL` to your backend **origin only** without `/api` (e.g. `https://planner.example.com` when proxying `/api/` via Nginx, or `https://api.example.com` on a dedicated API subdomain). Set `ALLOWED_ORIGINS` strictly to your HTTPS frontend origin(s).

### Local Development
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
streamlit run main.py --server.port 8501 --server.headless true
```

### Production (Behind TLS Reverse Proxy — Single-Worker FastAPI)
1. **Reverse Proxy (`deploy/nginx/ai-event-planner.conf`)**:
   - Terminates HTTPS (`443`, TLS 1.2/1.3) and redirects HTTP (`80`) to HTTPS (`301`).
   - Overwrites `X-Forwarded-For` cleanly with `$remote_addr` (never blindly forwarding client-supplied headers) so `backend/core/rate_limit.py` enforces accurate per-IP limits.
   - Proxies `/api/` to `127.0.0.1:8000` (`proxy_read_timeout 240s`) and `/` + WebSockets (`/_stcore/stream`) to `127.0.0.1:8501`.
2. **Backend Service (`deploy/systemd/ai-event-planner-api.service`)**:
   ```bash
   APP_ENV=production python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips=127.0.0.1
   ```
   > **Important:** Keep `--workers 1` for SQLite WAL single-writer harmony and consistent per-process rate limiting.
3. **Frontend Service (`deploy/systemd/ai-event-planner-ui.service`)**:
   ```bash
   APP_ENV=production streamlit run main.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --server.enableCORS true --server.enableXsrfProtection true
   ```

### Post-Deploy Smoke Checks
```bash
curl -fsS https://planner.example.com/api/v1/health
curl -s -o /dev/null -w "%{http_code}\n" https://planner.example.com/docs   # Expected: 404 when ENABLE_API_DOCS=false
```

---

## 7. Health Checks, Logging & Monitoring

- **Health Endpoint (`GET /api/v1/health` and `GET /api/health`)**:
  - Returns HTTP `200` with `{"status": "healthy", "app": ..., "version": ..., "environment": ..., "dependencies": {"sqlite": {"status": "ok", "journal_mode": "wal"}, "chromadb": {"status": "ok", "chunks": ...}}}`.
  - Returns HTTP `503` (`"status": "degraded"`) if SQLite cannot answer `SELECT 1`.
  - Intentionally does **not** call external Gemini or Google Maps APIs so health probes stay sub-second and free of quota burn.
- **Structured Logging (`backend/core/logging_config.py`)**:
  - Outputs timestamped structured records to stdout and `LOG_DIR/app.log` (automatically disabled when `TESTING=1`).
  - `SecretSanitizingFilter` redacts Bearer JWTs, Google `AIza...` keys, `jwt_secret`, passwords, and `reset_token` values before writing logs.

---

## 8. Pre-Go-Live Security & Reliability Checklist

- [ ] `APP_ENV=production` and strong random `JWT_SECRET` (`>= 32` chars) configured
- [ ] `ENABLE_API_DOCS=false` confirmed (verify `/docs` returns HTTP `404`)
- [ ] `ALLOWED_ORIGINS` restricted strictly to production Streamlit URL(s)
- [ ] HTTPS enabled with HSTS and `proxy-headers` configured on reverse proxy
- [ ] `GEMINI_API_KEY` set server-side only; `GEMINI_MODEL` verified active
- [ ] `GOOGLE_MAPS_API_KEY` (server-restricted) and optional `GOOGLE_MAPS_BROWSER_KEY` (referrer-restricted) configured
- [ ] Persistent volume mounted for `data/` (`event_planner.db`, `chroma`, `rag_documents`, `logs`, `backups`)
- [ ] Scheduled `python -m database.backup backup` cron job + off-host sync active and tested with `verify`
- [ ] SMTP configured so forgot-password reset links deliver out of band
- [ ] `GET /api/v1/health` returns `200` (`sqlite.status == "ok"`)
