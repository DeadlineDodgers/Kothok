# F0-9: Answer Engine interface with stub; dev login, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Samidul Islam (B) · **Status:** Draft

**Design:** [architecture.md §6.2–6.4, §10](../02-architecture/architecture.md#6-backend-design) · **Level:** Standard

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton *(skipped for F0 tasks per `.claude/skills/feature/SKILL.md`)*
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

Before building the real search-and-LLM pipeline or Google OAuth, the thin slice (`F0-10`) needs two things: a streaming Answer Engine stub and a local-only sign-in endpoint. This task defines the `AnswerEngine` async stream interface backed by `FakeLLM`, and adds `POST /api/v1/auth/dev-login` (disabled in production per `FR-1.08`).

*Figure 1: How dev login and the Answer Engine stub work.*

```mermaid
flowchart TB
    A[POST /api/v1/auth/dev-login] --> B{APP_ENV != production?}
    B -->|yes| C[Set signed session cookie]
    B -->|no| D[404 disabled]
    E[Question to AnswerEngine] --> F[StubAnswerEngine]
    F --> G[FakeLLM.stream]
    G --> H[Stream AnswerChunks]
```

*Dev login issues a signed cookie only outside production, and `StubAnswerEngine` streams fake tokens from `FakeLLM`.*

**Planned files**

```
backend/app/modules/__init__.py                 Backend domain modules package
backend/app/modules/answer_engine/interface.py  AnswerRequest, AnswerChunk, AnswerEngine protocol, StubAnswerEngine
backend/app/modules/auth/schemas.py             DevLoginRequest and AuthUserResponse schemas
backend/app/modules/auth/service.py             Signed session cookie helpers + current_user dependency
backend/app/modules/auth/router.py              POST /api/v1/auth/dev-login and GET /api/v1/auth/me
backend/app/main.py                             Mounts auth router under /api/v1
backend/tests/test_answer_engine_stub.py        Verifies StubAnswerEngine streams AnswerChunks
backend/tests/test_dev_auth.py                  Verifies dev login, cookie signing, and production disablement (FR-1.08)
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [backend/app/providers/base.py](../../backend/app/providers/base.py) | Shows `LLM.stream()` and `TokenChunk` that `StubAnswerEngine` wraps. |
| [architecture.md §6.3–6.4](../02-architecture/architecture.md#63-request-path) | Shows `/api/v1` routing and the Answer Engine contract. |
| [srs.md FR-1.08](../01-requirements/srs.md) | Requires dev login to be disabled whenever `APP_ENV` is `production`. |

## 2. The skeleton

*(Skipped for `F0-9` — foundation tasks go directly from Stage 1: Map to Stage 3: Build.)*

## 3. Build log

### F0-9: Answer Engine interface with stub; dev login

- **What changed:** Added `AnswerEngine` protocol & `StubAnswerEngine` (`backend/app/modules/answer_engine/interface.py`), HMAC-signed session cookie helpers + `current_user` (`auth/service.py`), `POST /api/v1/auth/dev-login` & `GET /api/v1/auth/me` (`auth/router.py`), mounted under `/api/v1` in `main.py`, and added unit/API tests.
- **Why this way:** Wrapping `FakeLLM.stream()` keeps the async streaming contract identical to the real Answer Engine; stateless HMAC-SHA256 cookies prove auth without needing a `users` DB table before `F1-2`.
- **Rejected:** Returning a single non-streamed string; skipping signature verification on the dev cookie.
- **Read this file:** [backend/app/modules/answer_engine/interface.py](../../backend/app/modules/answer_engine/interface.py)

## 4. Debrief

### What happened

`StubAnswerEngine` implements the `AnswerEngine` streaming protocol by wrapping `FakeLLM.stream()`, and `/api/v1/auth/dev-login` issues an HMAC-SHA256 signed `HttpOnly` cookie (`kothok_session`) that `current_user` verifies on `/api/v1/auth/me`.

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| Wrap `FakeLLM.stream()` | Matches the real async streaming contract for `F0-10` | No real retrieval/grounding yet |
| HMAC-SHA256 signed cookie | Stateless auth without needing `users` table before `F1-2` | Cannot revoke individual sessions until DB sessions land |
| Check `APP_ENV == "production"` first | Guarantees `FR-1.08` even if `DEV_LOGIN_ENABLED=true` | Local testing must use `APP_ENV=local` or `ci` |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| `StubAnswerEngine` not streaming | `backend/app/modules/answer_engine/interface.py` |
| `dev-login` returns 403/404 | `backend/app/modules/auth/router.py` & `.env` |
| `/auth/me` returns 401 | `backend/app/modules/auth/service.py` (`SESSION_SECRET`) |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [backend/app/modules/answer_engine/interface.py](../../backend/app/modules/answer_engine/interface.py) | Shows the streaming Answer Engine contract | 3 |
| 2 | [backend/app/modules/auth/service.py](../../backend/app/modules/auth/service.py) | Shows HMAC cookie signing and verification | 3 |

### Try it yourself

1. Run `curl -c cookies.txt -X POST http://localhost:8000/api/v1/auth/dev-login -H "Content-Type: application/json" -d "{}"` and `curl -b cookies.txt http://localhost:8000/api/v1/auth/me`.
2. Delete `cookies.txt` afterwards.

### Worth revisiting

- Why `StubAnswerEngine` yields `AnswerChunk`s as an `AsyncIterator` (streaming first tokens immediately for chat/voice latency).
- Why `FR-1.08` disables `/api/v1/auth/dev-login` whenever `APP_ENV == "production"`, even if `DEV_LOGIN_ENABLED=true`.
- Why tampering with `kothok_session` fails `hmac.compare_digest` (401) and how `ProviderError` propagates out of `stream_answer`.
