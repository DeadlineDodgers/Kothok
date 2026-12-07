# ADR-0009: FastAPI + SQLAlchemy 2.0 async; raw SQL on the retrieval hot path

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS C-1, NFR-P-03

## Context
The backend must share a language with the AI code, provide an OpenAPI contract for the frontend, and keep the hot path fast.

## Decision
Use **FastAPI** (async, Pydantic v2, uvloop, orjson). Use **SQLAlchemy 2.0 async with asyncpg** and Alembic for normal data access. Write the **retrieval hot path** (hybrid search, RRF) as hand-written SQL.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **SQLAlchemy async + raw hot path** | Fast to build CRUD; full control where speed matters | Two styles to know |
| SQLModel | Less code for simple models | Weaker for complex queries and async edge cases |
| Raw asyncpg everywhere | Fastest, explicit | Slow to build all CRUD by hand |
| Django / NestJS | Batteries included | Different language from AI code (NestJS) or sync-first (Django) |

## Consequences
- **Positive:** OpenAPI generated automatically; typed schemas; fast retrieval.
- **Negative:** async SQLAlchemy needs care (no lazy loading).
- **Follow-up:** AGENTS.md rules on lazy loading and hot-path SQL.

## Verification
NFR-P-03 (≤ 60 ms backend work) and NFR-P-05 measured.
