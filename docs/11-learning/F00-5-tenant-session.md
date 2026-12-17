# F0-5: Tenant session, base models, RLS pattern, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Samidul Islam (B) · **Status:** Draft

**Design:** [architecture.md §9.1](../02-architecture/architecture.md) · [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) · **Level:** Deep

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton *(skipped for F0 tasks per `.claude/skills/feature/SKILL.md`)*
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

Many businesses share one PostgreSQL database, so a missing `WHERE` clause in Python must never leak one business's data to another. This task sets up the shared SQLAlchemy base models, a tenant-scoped database session (`SET LOCAL app.workspace_id`), and a reusable PostgreSQL Row-Level Security (RLS) policy pattern with an isolation test.

*Figure 1: How a tenant-scoped database session isolates every query.*

```mermaid
flowchart TB
    A[Request with workspace_id] --> B[Open DB transaction]
    B --> C[SET LOCAL app.workspace_id]
    C --> D[Query runs as app role]
    D --> E[(PostgreSQL RLS checks workspace_id)]
    E --> F[Only matching workspace rows returned]
```

*Every database transaction sets `app.workspace_id` locally for that transaction, and PostgreSQL's RLS policy filters rows automatically.*

**Planned files**

```
backend/app/core/config.py          Adds database_url setting from environment variables
backend/app/core/db.py              Async engine, session factory, Base, TenantMixin, tenant_session()
backend/app/core/rls.py             Helper SQL for enabling FORCE RLS and workspace policy in migrations
backend/alembic/env.py              Connects target_metadata = Base.metadata
backend/alembic/versions/0001_...   Initial migration proving the RLS policy pattern
backend/tests/test_rls_isolation.py Proves workspace A cannot see workspace B and unset session sees 0 rows
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) | Explains shared tables + `FORCE ROW LEVEL SECURITY` + `SET LOCAL` + `app` vs `admin` roles. |
| [docker/db/init/01-roles.sh](../../docker/db/init/01-roles.sh) | Shows how the `app` role is created with `NOBYPASSRLS`. |
| [backend/alembic/env.py](../../backend/alembic/env.py) | Shows how migrations run as `admin` (`DATABASE_ADMIN_URL`). |

## 2. The skeleton

*(Skipped for `F0-5` — foundation tasks go directly from Stage 1: Map to Stage 3: Build.)*

## 3. Build log

### F0-5: Tenant session, base models, RLS pattern, isolation test

- **What changed:** Added `database_url` in `config.py`, `Base`/`TenantMixin`/`uuid7`/`tenant_session`/`RlsProbe` in `db.py`, `enable_rls_sql`/`disable_rls_sql` in `rls.py`, wired `Base.metadata` in `alembic/env.py`, added migration `0001_add_rls_probes_pattern.py`, and added unit + RLS isolation tests.
- **Why this way:** `set_config('app.workspace_id', :wid, true)` is parameterized and transaction-local (`SET LOCAL`), and `FORCE ROW LEVEL SECURITY` ensures even table-owner queries respect RLS when not `BYPASSRLS`.
- **Rejected:** Connection-level `SET` (unsafe with connection pooling); filtering only in Python `WHERE` clauses (one forgotten filter leaks data).
- **Read this file:** [backend/app/core/db.py](../../backend/app/core/db.py)

## 4. Debrief

### What happened

Every tenant-scoped query runs inside `tenant_session(workspace_id)`, which opens a transaction as the `app` role (`NOBYPASSRLS`), runs `SELECT set_config('app.workspace_id', :wid, true)` (`SET LOCAL`), and lets PostgreSQL `FORCE ROW LEVEL SECURITY` filter rows by `workspace_id`. Migrations run separately as `admin` via `alembic upgrade head`.

```mermaid
flowchart TB
    A[tenant_session] --> B[set_config app.workspace_id local]
    B --> C[Query as app role]
    C --> D[PostgreSQL FORCE RLS]
    D --> E[Only matching workspace rows]
```

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| `set_config(..., true)` inside `session.begin()` | Transaction-local (`SET LOCAL`) clears automatically before connection pooling reuse | Queries must stay inside the `tenant_session` block |
| `FORCE ROW LEVEL SECURITY` + `NOBYPASSRLS` `app` role | Even a missing `WHERE` clause in Python cannot leak another tenant's data | Every new business table must call `enable_rls_sql()` in its migration |
| `RlsProbe` table in migration `0001` | Proves real Alembic + Postgres RLS end-to-end before business tables exist | One extra tiny table until/alongside real tables |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| Cross-tenant leak or permission denied on `app` | `backend/app/core/rls.py` and `docker/db/init/01-roles.sh` |
| Queries return 0 rows unexpectedly | Check caller is inside `async with tenant_session(workspace_id):` in `backend/app/core/db.py` |
| `alembic upgrade head` fails on `DATABASE_ADMIN_URL` | `.env` and `backend/alembic/env.py` |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) (Decision & Verification) | The exact isolation rules every feature must follow | 5 |
| 2 | [backend/app/core/db.py](../../backend/app/core/db.py) (`tenant_session`, `TenantMixin`) | How every service opens a tenant-scoped DB session | 5 |
| 3 | [backend/tests/test_rls_isolation.py](../../backend/tests/test_rls_isolation.py) (whole file) | How we prove isolation in tests | 5 |

### Try it yourself

1. In `backend/app/core/db.py`, temporarily comment out the `await session.execute(text("SELECT set_config(...)"))` line inside `tenant_session`.
2. Re-run `TEST_DATABASE_URL="postgresql+asyncpg://app:app@127.0.0.1:5432/app" uv run pytest tests/test_rls_isolation.py -v` and watch it fail because PostgreSQL refuses to insert/read without `app.workspace_id`.
3. Undo with `git checkout -- backend/app/core/db.py`.

### Worth revisiting

- How PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`) filters rows automatically even if Python omits `WHERE workspace_id = ...`.
- Why `SET LOCAL app.workspace_id` is safe with connection pooling, and why an unset session returns 0 rows (fail-closed).
- Why `DELETE` across workspaces affects 0 rows under RLS, why `admin` vs `app` roles are separated, and why every new business table migration must call `enable_rls_sql()`.
