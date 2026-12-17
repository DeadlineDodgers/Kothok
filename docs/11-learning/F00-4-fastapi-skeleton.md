# F0-4: FastAPI skeleton, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Samidul Islam (B) · **Status:** Draft

**Design:** [architecture.md §6, §10, §12](../02-architecture/architecture.md#6-backend-design) · **Level:** Light

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton *(skipped for F0 tasks per `.claude/skills/feature/SKILL.md`)*
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

The backend needs a clean starting point so every future feature has a place to live and runs the same way in Docker on every laptop. This task sets up the FastAPI web app, reads all settings from environment variables, formats every error the same way, and writes structured logs with a request ID.

*Figure 1: How a request moves through the FastAPI skeleton.*

```mermaid
flowchart TB
    A[Browser or client] --> B[Request ID and logging]
    B --> C[FastAPI router]
    C --> D{Success or error?}
    D -->|ok| E[JSON response]
    D -->|error| F[Standard error JSON]
```

*Every HTTP request gets a tracking ID first, goes to a route, and returns either normal JSON or one standard error shape.*

**Planned files**

```
backend/pyproject.toml          Python dependencies (FastAPI, pydantic-settings, structlog, test tools)
backend/Dockerfile              Container image for the backend API
backend/app/main.py             FastAPI app factory, middleware, error handler, /health route
backend/app/core/config.py      Reads and validates settings from environment variables
backend/app/core/errors.py      AppError base class and single JSON error handler
backend/app/core/logging.py     Configures structlog and attaches request_id to every log line
backend/tests/test_health.py    Tests for /health, error format, config, and request_id header
docker-compose.yml              Adds the api service and healthcheck
docker-compose.override.yml     Exposes port 8000 on localhost for development
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [architecture.md §6.2–6.3](../02-architecture/architecture.md#62-code-organisation-by-domain-module) | Shows the `backend/app/` folder layout, request path, and standard error format. |
| [architecture.md §12](../02-architecture/architecture.md#12-repository-layout) | Shows how `backend/` and `Dockerfile` fit into the repository. |
| [.env.example](../../.env.example) | Lists the environment variables that `config.py` must read. |

## 2. The skeleton

*(Skipped for `F0-4` — foundation tasks go directly from Stage 1: Map to Stage 3: Build.)*

## 3. Build log

### F0-4: FastAPI skeleton

- **What changed:** Created `backend/` (`pyproject.toml`, `Dockerfile`, `app/main.py`, `app/core/config.py`, `logging.py`, `errors.py`, `tests/test_health.py`) and added the `api` service to `docker-compose.yml` and `docker-compose.override.yml`.
- **Why this way:** Pure ASGI `RequestIDMiddleware` avoids streaming issues, `pydantic-settings` validates env vars at startup, and a single global error handler guarantees `{code, message, details}` for every error.
- **Rejected:** `os.getenv()` scattered across modules; Starlette `BaseHTTPMiddleware` (breaks streaming responses later).
- **Read this file:** [backend/app/main.py](../../backend/app/main.py)

## 4. Debrief

### What happened

Every HTTP request enters `RequestIDMiddleware` first, gets a `request_id` bound to `structlog`, runs through FastAPI, and exits either as normal JSON or through the single global error handler. Since `F0-4` is a foundation task, we built this directly without a separate skeleton stage.

```mermaid
flowchart TB
    A[Client] --> B[RequestIDMiddleware]
    B --> C[FastAPI /health or route]
    C -->|ok| D[JSON + X-Request-ID]
    C -->|error| E[errors.py -> standard JSON + X-Request-ID]
```

*Every request enters through `RequestIDMiddleware` and exits with `X-Request-ID`, whether it succeeds or fails.*

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| `pydantic-settings` for config | Fails fast on missing/unsafe env vars at startup (`NFR-PO-02`, `NFR-S-03`) | Must add new env vars to `Settings` and `.env.example` |
| Pure ASGI `RequestIDMiddleware` | Works with streaming and WebSockets without buffering | Slightly lower-level than `@app.middleware("http")` |
| Single global error handler | Guarantees `{code, message, details}` and hides stack traces | Every new domain error should subclass `AppError` |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| Container fails to start or missing env var | `backend/app/core/config.py` and `.env` |
| Error response has wrong shape or leaks details | `backend/app/core/errors.py` |
| Missing `request_id` or unreadable logs | `backend/app/core/logging.py` |
| `api` container unhealthy in Docker | `docker-compose.yml` (`api.healthcheck`) and `backend/app/main.py` |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [architecture.md §6.2–6.3](../02-architecture/architecture.md#62-code-organisation-by-domain-module) | Shows how future modules plug into `app/core/` | 5 |
| 2 | [backend/app/core/errors.py](../../backend/app/core/errors.py) | Shows `AppError` and how exceptions map to JSON | 5 |
| 3 | [backend/app/core/logging.py](../../backend/app/core/logging.py) | Shows how `request_id` is bound per request | 5 |

### Try it yourself

1. Add a temporary field `app_name: str = "Kothok"` to `Settings` in `backend/app/core/config.py` and include it in `/health` in `backend/app/main.py`.
2. Hit `http://localhost:8000/health` (uvicorn `--reload` picks it up automatically) to see `"app_name": "Kothok"`.
3. Undo it with `git checkout -- backend/app/core/config.py backend/app/main.py`.

### Worth revisiting

- How the single global error handler and `request_id` logging work together when an unexpected error occurs.
- Why `Settings` fails fast at startup if `APP_ENV=production` and `SESSION_SECRET` is still `"change-me"`.
