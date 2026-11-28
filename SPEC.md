# Specification: Incident Triage Backend (`incident_api`)

## 1. Objective
Build a modular Python backend and CLI service (`incident_api`) that manages technical incidents, root-cause notes, and triage actions backed by a PostgreSQL database running on `localhost`. The project must use `uv` as its project and environment manager with a complete `pyproject.toml` and generated `uv.lock` lockfile, expose a FastAPI REST API with auto-generated OpenAPI / Swagger documentation (`/docs`), and integrate an optional LLM triage client with a deterministic local fallback.

---

## 2. Environment, Project Management & Runtime Assumptions
- **Project & Package Manager**: `uv` (`pyproject.toml` + `uv.lock`)
- **Language**: Python 3.11+
- **Database**: PostgreSQL running on `localhost` (default port `5432`)
- **Configuration via Environment Variables** (with sensible defaults):
  - `DATABASE_URL` (default: `postgresql://postgres:secret@localhost:5432/incident_ledger`)
  - `LLM_BASE_URL` (default: `http://mac-studio:11434/v1`)
  - `LLM_MODEL` (default: `inkling-2-mini:26b-a5b`)
  - `LLM_TIMEOUT_SECONDS` (default: `30`)
  - `OFFLINE_MODE` (default: `false` — when `true`, skips network LLM calls and uses deterministic rule-based triage)
  - `API_HOST` (default: `127.0.0.1`)
  - `API_PORT` (default: `8000`)
  - `CORS_ORIGINS` (default: `["http://localhost:5173", "http://127.0.0.1:5173"]`)
- **Dependencies** (declared in `pyproject.toml` and locked in `uv.lock`):
  - Runtime: `psycopg[binary]` (v3), `pydantic` (v2), `fastapi`, `uvicorn`, `httpx`
  - Dev / Test: `pytest`, `pytest-asyncio`
- **Execution Workflow**:
  - Use `uv sync` and `uv run` to provision the environment, install `incident_api` in editable mode, run CLI commands, and execute `pytest`.

---

## 3. Project Structure
Create a clean, idiomatic Python layout:

```text
incident_api/
├── pyproject.toml
├── uv.lock
├── SPEC.md
├── README.md
├── src/
│   └── incident_api/
│       ├── __init__.py
│       ├── config.py
│       ├── db.py
│       ├── models.py
│       ├── llm.py
│       ├── service.py
│       ├── api.py
│       └── cli.py
└── tests/
    ├── conftest.py
    ├── test_schema_and_crud.py
    ├── test_runtime_workflows.py
    └── test_fastapi_endpoints.py
```

---

## 4. Relational Schema (`localhost` PostgreSQL)
Implement idempotent schema creation (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`) in `db.py`:

### 4.1 `services`
Represents monitored systems or components.
- `id`: `SERIAL PRIMARY KEY`
- `slug`: `VARCHAR(64) NOT NULL UNIQUE`
- `display_name`: `VARCHAR(128) NOT NULL`
- `tier`: `SMALLINT NOT NULL CHECK (tier BETWEEN 1 AND 5)`
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

### 4.2 `incidents`
Represents reported incidents tied to a service.
- `id`: `SERIAL PRIMARY KEY`
- `external_key`: `VARCHAR(64) NOT NULL UNIQUE`
- `service_id`: `INTEGER NOT NULL REFERENCES services(id) ON DELETE RESTRICT`
- `title`: `VARCHAR(200) NOT NULL`
- `description`: `TEXT NOT NULL`
- `severity`: `VARCHAR(16) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical'))`
- `status`: `VARCHAR(16) NOT NULL CHECK (status IN ('open', 'triaged', 'mitigated', 'closed'))`
- `triage_summary`: `TEXT`
- `triage_confidence`: `NUMERIC(4,3) CHECK (triage_confidence BETWEEN 0 AND 1)`
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

### 4.3 `incident_events`
Append-only audit and state-transition log for each incident.
- `id`: `SERIAL PRIMARY KEY`
- `incident_id`: `INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE`
- `event_type`: `VARCHAR(32) NOT NULL` (e.g., `'created'`, `'triaged'`, `'status_changed'`, `'note_added'`)
- `payload`: `JSONB NOT NULL DEFAULT '{}'::jsonb`
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

### 4.4 Indexes
- `idx_incidents_service_status` on `incidents (service_id, status)`
- `idx_incident_events_incident_id` on `incident_events (incident_id, created_at DESC)`

---

## 5. Runtime Database & Domain Requirements
1. **Transactional Multi-Table Writes**: Creating an incident must insert into `incidents` and append a `'created'` row to `incident_events` within a single transaction, rolling back cleanly with no orphan rows on error.
2. **Read-Before-Write & State Machine Enforcement**: Updating `status` must query the current row from PostgreSQL first, validate allowed transitions (`open -> triaged -> mitigated -> closed`, plus reopening `closed -> open` or `mitigated -> open`), update `incidents.status` and `incidents.updated_at`, and append a `'status_changed'` event (`{"from": old_status, "to": new_status}`) to `incident_events`. Reject invalid transitions with a clear domain error (mapped to HTTP `400` in FastAPI) without mutating state.
3. **LLM Triage with Database Persistence**: Triaging an incident reads the incident and its parent `service` row from PostgreSQL, calls `http://mac-studio:11434/v1` with model `inkling-2-mini:26b-a5b` (or uses deterministic rule-based fallback if `OFFLINE_MODE=true` or the endpoint is unreachable within `LLM_TIMEOUT_SECONDS`), persists `triage_summary`, `triage_confidence`, and `severity` (as applicable) to `incidents`, and inserts a `'triaged'` row into `incident_events`.
4. **Live Aggregation Queries**: Summary reporting executes SQL aggregation queries (`COUNT`, `GROUP BY`, conditional filters) across `services` and `incidents`.
5. **Simulated Batch Run (`simulate`)**: Executes an end-to-end database workflow (registering services, creating incidents, running triage, transitioning statuses, attempting one intentional invalid transition to verify rejection, and printing the summary).

---

## 6. FastAPI REST API & OpenAPI / Swagger Docs
Expose the FastAPI application (`incident_api.api:app`) with auto-generated OpenAPI schema (`/openapi.json`) and Swagger UI (`/docs`), backed by typed Pydantic v2 models:
- `GET /api/v1/health`
- `GET /api/v1/services`
- `POST /api/v1/services`
- `GET /api/v1/incidents` (supports optional `status`, `severity`, and `service_slug` query filters)
- `POST /api/v1/incidents`
- `GET /api/v1/incidents/{external_key}` (returns incident details plus `events` history)
- `POST /api/v1/incidents/{external_key}/triage`
- `POST /api/v1/incidents/{external_key}/transition`
- `GET /api/v1/summary`

---

## 7. CLI Commands (`uv run incident-api`)
- `init-db`
- `register-service --slug <slug> --name <name> --tier <1-5>`
- `create-incident --key <key> --service <slug> --title <title> --description <desc> [--severity <sev>]`
- `triage --key <key>`
- `transition --key <key> --status <status> [--reason <reason>]`
- `summary`
- `serve [--host 127.0.0.1] [--port 8000]`
- `simulate`

---

## 8. Verification & Acceptance Criteria
1. `pyproject.toml` configures `[project.scripts]` (`incident-api`), `src/` build layout, and runtime/test dependencies, and `uv.lock` is generated and up to date.
2. `uv sync` and `uv run pytest` pass with type-annotated modules and no import or syntax errors.
3. Tests verify idempotent schema setup, transactional rollback, valid/invalid status transitions, `incident_events` audit entries, offline/fallback and mocked/live LLM triage, FastAPI endpoints/status codes, and `/openapi.json` availability.
4. `README.md` documents `uv` setup, PostgreSQL configuration, `mac-studio` LLM settings, CLI usage, `uv run incident-api serve`, and Swagger access at `http://localhost:8000/docs`.