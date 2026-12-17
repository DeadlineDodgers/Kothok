# F00-3: Alembic setup and backend CI, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [architecture.md](../02-architecture/architecture.md) (§2, §6.2, §11.8, §12) · **Level:** Standard · **Issue:** [#4](https://github.com/DeadlineDodgers/Kothok/issues/4)

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton *(skipped for F0 tasks per `.claude/skills/feature/SKILL.md`)*
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

Right now there is no Python project, migration tool, or automated check for backend code. This task sets up **Alembic** (to apply database changes safely in Docker) and **backend CI** (so every pull request is automatically checked for style, types, and tests before merging).

*Figure 1: How migrations and CI work.*

```mermaid
flowchart TB
    A[Developer pushes branch] --> B[GitHub Actions CI]
    B --> C[Lint + Type check + Tests]
    D[make migrate in Docker] --> E[Alembic reads admin DB URL]
    E --> F[Postgres schema updated]
```

*This diagram shows two paths: CI checks every PR automatically, while `make migrate` updates Postgres through Alembic using the admin role.*

**Planned files**

```
backend/pyproject.toml                 Python 3.12 dependencies and ruff/mypy/pytest settings (uv)
backend/uv.lock                        Locked dependency versions for Docker and CI
backend/Dockerfile                     Backend image used by migrate, lint, and test in Docker
backend/alembic.ini                    Alembic configuration pointing to backend/alembic/
backend/alembic/env.py                 Async migration runner using DATABASE_ADMIN_URL
backend/alembic/versions/              Folder holding versioned database migration files
backend/tests/test_smoke.py            Minimal test so pytest and coverage run in CI
.github/workflows/backend-ci.yml       GitHub Actions job running lint, mypy, and pytest on PRs
Makefile                               Adds migrate, lint, and test targets running in Docker
docker-compose.yml                     Adds backend/migrate container definition for Compose
docs/traceability.md                   Updates NFR-M-02 and NFR-M-03 rows
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [architecture.md §2 & §12](../02-architecture/architecture.md) | Lists the chosen Python tools (`uv`, `ruff`, `mypy`, `pytest`) and `backend/` layout |
| [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) | Explains why migrations use the `admin` role (`DATABASE_ADMIN_URL`) instead of `app` |
| [AGENTS.md §6 & §9](../../AGENTS.md) | Defines Python style rules and the `make migrate`, `make lint`, `make test` commands |

## 2. The skeleton

*Skipped for foundation tasks (`F0-3`).*

## 3. Build log

### F0-3: Alembic setup and backend CI

- **What changed:** Added `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, async `backend/alembic/` setup reading `DATABASE_ADMIN_URL`, `backend/tests/test_smoke.py`, `backend` service + `migrate`/`lint`/`test` targets in `docker-compose.yml` / `Makefile`, `.github/workflows/backend-ci.yml`, and updated `docs/traceability.md`.
- **Why this way:** Put the `uv` virtualenv at `/opt/venv` in `backend/Dockerfile` and bind-mounted `./backend:/app` in `docker-compose.override.yml`, so local edits are picked up immediately without rebuilding the image. Enforced `DATABASE_ADMIN_URL` in `alembic/env.py` with no fallback to `DATABASE_URL` so migrations can never accidentally run as the `app` role.
- **Rejected:** Installing Python/uv on the host (breaks Docker-only rule) or running Alembic synchronously with `psycopg2` (async `asyncpg` matches the rest of the backend).
- **Read this file:** [backend/alembic/env.py](../../backend/alembic/env.py) and [.github/workflows/backend-ci.yml](../../.github/workflows/backend-ci.yml)

## 4. Debrief

### What happened

```mermaid
flowchart TB
    A[make lint / make test] --> B[backend container in Docker]
    C[PR to dev or main] --> D[GitHub Actions CI]
    E[make migrate] --> B --> F[Alembic + DATABASE_ADMIN_URL -> Postgres]
```

Everything planned in Stage 1 was built directly (Stage 2 was skipped for this `F0` task). In addition to the planned files, we added `/opt/venv` in `backend/Dockerfile` and a `./backend:/app` bind mount in `docker-compose.override.yml` so local code edits are picked up immediately without rebuilding the image.

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| Require `DATABASE_ADMIN_URL` in `alembic/env.py` | Migrations must run as `admin`, never `app` (ADR-0007) | Fails fast if `DATABASE_ADMIN_URL` is missing |
| Put `uv` virtualenv at `/opt/venv` + bind-mount `./backend:/app` | `make lint`/`test`/`migrate` see local edits without rebuilding | Adding a new dependency to `pyproject.toml` still needs `docker compose build backend` |
| Gate `app/` 70% coverage on `[ -d app ]` in CI | `backend/app/` is created in `F0-4`, so CI passes today without fake modules | The 70% gate only activates once `F0-4` adds `app/` |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| `make migrate` says `DATABASE_ADMIN_URL is required` | `.env` and `backend/alembic/env.py` |
| `make lint` fails on import order or formatting | `backend/pyproject.toml` (`[tool.ruff]`) |
| `make test` cannot find a newly added Python package | `backend/Dockerfile` (rebuild with `docker compose build backend`) |
| GitHub Actions fails on `uv sync --frozen` | `backend/uv.lock` (regenerate lockfile after editing `pyproject.toml`) |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [backend/alembic/env.py](../../backend/alembic/env.py) (whole file) | Shows how async migrations connect as `admin` | 5 |
| 2 | [.github/workflows/backend-ci.yml](../../.github/workflows/backend-ci.yml) (whole file) | Shows every check that runs on a PR | 3 |
| 3 | [backend/pyproject.toml](../../backend/pyproject.toml) (whole file) | Shows dependencies and `ruff`/`mypy`/`pytest` rules | 5 |
| 4 | [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) (Decision) | Explains why `admin` and `app` roles are separate | 5 |

### Try it yourself

1. Add an unused import like `import json` at the top of `backend/tests/test_smoke.py` and run `make lint`.
2. You should see `ruff` fail with `F401: 'json' imported but unused`.
3. Undo it by deleting the `import json` line and re-running `make lint` to see `All checks passed!`.

### Worth revisiting

- Why `docker compose build backend` is needed after changing `backend/pyproject.toml` (`/opt/venv` lives inside the image, not on the laptop)
- Why `alembic/env.py` requires `DATABASE_ADMIN_URL` (`admin` owns tables) and never falls back to `DATABASE_URL` (`app` has no schema permissions per ADR-0007)
