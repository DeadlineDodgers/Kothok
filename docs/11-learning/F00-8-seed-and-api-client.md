# F0-8: Seed script and generated API client, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Design:** [architecture.md §5.2 & §6.3](../02-architecture/architecture.md), [team-plan.md §5.3 & §6.1](../00-overview/team-plan.md), [ADR-0020](../03-decisions/adr/0020-nextjs-shadcn-next-intl.md) (a foundation task, so no feature design doc) · **Level:** Light · **Issue:** #9

**Requirements:** `CI-02` (dashboard communicates with backend through a versioned REST API under `/api/v1`, described by an OpenAPI document) and `AGENTS.md` §3 Rule 9 (never hand-write frontend API types; regenerate via `make api-client`).

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton (skipped: foundation task)
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

The frontend must never hand-write TypeScript types for backend endpoints, and every developer needs one command (`make seed`) to populate demo workspaces (shop, bank, Islamic site) in PostgreSQL. F0-8 adds an idempotent `backend/scripts/seed.py` (with `make seed`) and wires `openapi-typescript` + `openapi-fetch` in `frontend/src/api/` (with `make api-client`) so the frontend and backend stay in sync from day one.

*Figure 1: Contract-first API client generation and idempotent database seeding.*

```mermaid
flowchart TD
    A[FastAPI Pydantic schemas] --> B[Export openapi.json]
    B --> C[openapi-typescript]
    C --> D[frontend/src/api/schema.d.ts + client.ts]
    E[make seed] --> F[backend/scripts/seed.py]
    F --> G[Demo shop, bank, Islamic site in PostgreSQL]
```

Whenever a backend route or schema changes, `make api-client` regenerates `frontend/src/api/schema.d.ts` directly from FastAPI's OpenAPI spec so TypeScript catches any mismatch at build time.

**Planned files**

```
backend/scripts/__init__.py              package marker
backend/scripts/seed.py                  idempotent seed script for demo shop, bank, and Islamic site (uses tenant_session)
backend/tests/test_seed.py               unit test verifying seed data definitions and idempotency
frontend/package.json                    add openapi-fetch, openapi-typescript, and generate:api script
frontend/src/api/schema.d.ts             generated OpenAPI TypeScript types (never hand-edited)
frontend/src/api/client.ts               typed openapi-fetch client configured with NEXT_PUBLIC_API_URL
frontend/src/api/client.test.ts          Vitest test verifying the typed API client exports
Makefile                                 add `make seed` and `make api-client` targets
docs/traceability.md                     update `CI-02` row
docs/11-learning/F00-8-seed-and-api-client.md   this walkthrough
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [team-plan.md §6.1 API contracts](../00-overview/team-plan.md) | Explains why backend Pydantic schemas are the single source of truth |
| [architecture.md §5.2 & §6.3](../02-architecture/architecture.md) | Shows `openapi-typescript` + `openapi-fetch` and `/api/v1` |
| [backend/app/core/db.py](../../backend/app/core/db.py) | Shows `tenant_session` and `RlsProbe` used by the current schema |

## 2. The skeleton

Skipped: F0-8 is a foundation task (see the `feature` skill).

## 3. Build log

### F0-8: Seed script and generated API client

- **What changed:**
  - `backend/scripts/seed.py` & `backend/tests/test_seed.py`: idempotent demo seed script (`demo-ecommerce-shop`, `demo-bank`, `demo-islamic-site`) using `tenant_session`.
  - `frontend/package.json`, `frontend/pnpm-lock.yaml`, `frontend/src/api/schema.d.ts`, `frontend/src/api/client.ts`, `frontend/src/api/client.test.ts`: `openapi-typescript` + `openapi-fetch` typed client generated from FastAPI's OpenAPI spec.
  - `Makefile`: added `make seed` and `make api-client` targets.
  - `docs/traceability.md`: updated `CI-02` row to `Implemented`.
- **Why this way:** Exporting `app.openapi()` directly from Python means `make api-client` works without starting a live HTTP server.
- **Rejected:** Hand-writing TypeScript interfaces (`AGENTS.md` §3 Rule 9); seeding via raw SQL outside `tenant_session`.
- **Read this file:** `frontend/src/api/client.ts` and `backend/scripts/seed.py`.

## 4. Debrief

### What happened

Added `make seed` and `make api-client`, generated `frontend/src/api/schema.d.ts` from FastAPI's OpenAPI spec, and verified `make lint && make test` pass across both backend and frontend in Docker.

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| Export `app.openapi()` in-process | No need to boot `api` + `db` just to regenerate types | Backend Python environment must import `app.main` cleanly |
| `openapi-typescript` + `openapi-fetch` | Zero-runtime-overhead types matching FastAPI schemas | Requires running `make api-client` after backend schema changes |
| Idempotent `seed.py` with fixed UUIDs | Safe to re-run `make seed` anytime without duplicates | Seeded tables expand as `F1`–`F3` add `workspaces`/`sources`/`facts` |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| Frontend TypeScript error after backend API change | Run `make api-client` and check `frontend/src/api/schema.d.ts` |
| `make seed` fails on missing tables | Run `make migrate` first |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | `docs/00-overview/team-plan.md` §6.1 | Why backend Pydantic schemas are the single source of truth | 2 |
| 2 | `frontend/src/api/client.ts` | How `openapi-fetch` binds `paths` to `NEXT_PUBLIC_API_URL` | 2 |

### Try it yourself

Run `make api-client` and `git diff frontend/src/api/schema.d.ts` to confirm the generated file is deterministic when no backend schema changed.

### Worth revisiting

- **What happens when a backend schema changes:** Running `make api-client` updates `schema.d.ts`, and `pnpm typecheck` (`tsc --noEmit`) immediately flags any frontend component still referencing the old field name.
