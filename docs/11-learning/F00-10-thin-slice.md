# F0-10: Thin slice (page → WebSocket → stub → streamed reply), Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** All (A, B, C) · **Status:** Draft

**Design:** [architecture.md §6.2, §7.2](../02-architecture/architecture.md#6-backend-design) · [ADR-0015](../03-decisions/adr/0015-websocket-chat-transport.md) · **Level:** Deep

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton *(skipped for F0 tasks per `.claude/skills/feature/SKILL.md`)*
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

Right now the frontend shell, backend API, and `StubAnswerEngine` all work separately, but nothing connects a browser page to the backend in real time. This task builds the first end-to-end thin slice: typing a question on the dashboard opens a WebSocket to FastAPI, runs `StubAnswerEngine`, and streams each word back onto the screen.

*Figure 1: How a message travels from the dashboard page to the stub and back.*

```mermaid
flowchart TB
    A[User types on Dashboard] --> B[WebSocket /api/v1/ws/chat]
    B --> C[StubAnswerEngine.stream_answer]
    C --> D[FakeLLM yields TokenChunks]
    D --> E[Server sends token JSON frames]
    E --> F[Page renders streamed reply]
```

*Each message goes over one open WebSocket connection and streams back token by token.*

**Planned files**

```
backend/app/modules/conversations/__init__.py   Conversations module package
backend/app/modules/conversations/ws.py         WebSocket /api/v1/ws/chat streaming StubAnswerEngine tokens
backend/app/main.py                             Mounts conversations WS router and CORS for frontend_url
backend/tests/test_ws_chat.py                   Tests WS /api/v1/ws/chat streaming and error handling
frontend/src/components/ThinSliceChat.tsx       Client chat box connecting to WS and rendering streamed tokens
frontend/src/components/ThinSliceChat.test.tsx  Vitest test for sending and rendering streamed WS replies
frontend/src/app/[locale]/(dashboard)/dashboard/page.tsx  Renders ThinSliceChat on the dashboard
frontend/messages/en.json & bn.json             English and Bangla translation keys for the chat box
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [ADR-0015](../03-decisions/adr/0015-websocket-chat-transport.md) | Explains why chat uses WebSockets instead of SSE or polling. |
| [backend/app/modules/answer_engine/interface.py](../../backend/app/modules/answer_engine/interface.py) | Shows `StubAnswerEngine.stream_answer()` that the WebSocket calls. |
| [frontend/src/app/[locale]/(dashboard)/dashboard/page.tsx](../../frontend/src/app/%5Blocale%5D/(dashboard)/dashboard/page.tsx) | Shows where the thin-slice chat UI mounts. |

## 2. The skeleton

*(Skipped for `F0-10` — foundation tasks go directly from Stage 1: Map to Stage 3: Build.)*

## 3. Build log

### F0-10: Thin slice

- **What changed:** Added `WS /api/v1/ws/chat` (`backend/app/modules/conversations/ws.py`), CORS + WS router mount in `main.py`, `backend/tests/test_ws_chat.py`, `ThinSliceChat.tsx` + `ThinSliceChat.test.tsx`, mounted it on `DashboardPage`, and added `en`/`bn` translation keys.
- **Why this way:** Typed JSON frames (`token`, `done`, `error`) keep the streaming protocol explicit and ready for `F8` and `F10`; `ThinSliceChat` uses `next-intl` so zero UI text is hardcoded.
- **Rejected:** Raw unframed text over WebSocket; hardcoding English strings in JSX.
- **Read this file:** [backend/app/modules/conversations/ws.py](../../backend/app/modules/conversations/ws.py)

## 4. Debrief

### What happened

Typing a question on `/dashboard` sends JSON over `WS /api/v1/ws/chat` to FastAPI, which calls `StubAnswerEngine.stream_answer()` (`FakeLLM`) and streams `token` and `done` frames back to `ThinSliceChat.tsx` in real time.

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| WebSocket `/api/v1/ws/chat` (`ADR-0015`) | Two-way streaming channel ready for live takeover in `F10` | Requires reconnect logic in production (`F8-2`) |
| Typed JSON frames (`token`, `done`, `error`) | Explicit end-of-stream and error signaling to the UI | Slightly more verbose than raw text |
| `next-intl` keys in `en.json` & `bn.json` | Enforces zero hardcoded UI strings (`NFR-L-03`) | Every new label needs both translations |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| Status stuck on `Disconnected` | `frontend/src/components/ThinSliceChat.tsx` (`getWsUrl()`) & `kothok-api-1` |
| WebSocket closes immediately (code 1008) | `backend/app/modules/conversations/ws.py` (`_resolve_workspace_id`) |
| Lint fails on JSX strings | `frontend/eslint.config.mjs` (`react/jsx-no-literals`) & `messages/*.json` |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [ADR-0015](../03-decisions/adr/0015-websocket-chat-transport.md) (Decision) | Why WebSocket was chosen for chat | 3 |
| 2 | [backend/app/modules/conversations/ws.py](../../backend/app/modules/conversations/ws.py) | Server-side WebSocket loop | 5 |
| 3 | [frontend/src/components/ThinSliceChat.tsx](../../frontend/src/components/ThinSliceChat.tsx) | Client-side WebSocket & token accumulation | 5 |

### Try it yourself

1. Open `http://localhost:3000/bn/dashboard` to see the Bangla UI + Bangla streamed reply.
2. Stop the `api` container (`docker compose stop api`) and watch the badge change to `Disconnected`.
3. Restart it (`docker compose start api`).

### Worth revisiting

- How WebSocket `token` and `done` frames stream a reply word by word onto the screen.
- Why `ADR-0015` uses a persistent two-way WebSocket instead of HTTP polling or SSE, and how the UI handles disconnects.
- How `ThinSliceChat.tsx` appends `token` frames, why `react/jsx-no-literals` enforces `en`/`bn` translations, and why `WS /api/v1/ws/chat` closes with `1008` when unauthenticated in production.
