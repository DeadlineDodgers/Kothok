# F0-10: Thin slice (page → WebSocket → stub → streamed reply), Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** All (driven by Jamil) · **Status:** Draft

**Design:** [architecture.md §7.2 Chat turn](../02-architecture/architecture.md) (F0 task: no feature design doc) · **Level:** Deep · **Issue:** #11

## Progress

- [x] Stage 1: Map
- [ ] Stage 2: Skeleton (skipped: foundation task)
- [x] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Every piece of the foundation exists (database, API, sign-in, Answer Engine stub, web page), but nothing connects them yet. F0-10 joins them into one working path: a person types a question on a page and sees a fake reply appear word by word.

*Figure 1: One chat turn in the thin slice.*

```mermaid
flowchart TB
    A[Chat page in the dashboard] -->|1. dev login sets a cookie| B[api: /auth/dev-login]
    A -->|2. opens WebSocket, sends question| C[api: /ws/chat]
    C -->|3. reads workspace from cookie| D[Session check]
    D -->|4. asks| E[Answer Engine stub]
    E -->|5. words, one by one| C
    C -->|6. delta, delta, ..., done| A
```

The page signs in, opens one live connection, and the reply streams back over it. The workspace always comes from the cookie, never from the message.

**Planned files**

```
backend/app/modules/conversations/__init__.py   new module (architecture.md §5 tree)
backend/app/modules/conversations/ws.py         /api/v1/ws/chat: check cookie + Origin, stream the stub's chunks
backend/app/modules/conversations/schemas.py    the socket messages: question in; delta, done, error out
backend/app/main.py                             add the ws router and CORS for FRONTEND_URL
backend/tests/test_chat_ws.py                   streams a reply; refuses no cookie; refuses a wrong Origin
frontend/src/app/[locale]/(dashboard)/dashboard/chat/page.tsx   the chat test page
frontend/src/components/ChatPanel.tsx           client component: dev login, socket, shows words as they arrive
frontend/src/components/ChatPanel.test.tsx      fake socket: the words appear, the error text appears
frontend/messages/en.json, bn.json              chat texts in both languages
docs/traceability.md                            F0-10 row
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [interface.py](../../backend/app/modules/answer_engine/interface.py) (`StubAnswerEngine.stream_answer`) | This is what the socket calls. It yields `AnswerChunk`s. |
| [auth/service.py](../../backend/app/modules/auth/service.py) (`verify_session`) | The socket reuses this to know who is talking and which workspace. |
| [architecture.md §7.2](../02-architecture/architecture.md) and §5 rule "Async I/O only" | The real chat turn this slice is a small version of. |

**Decisions (agreed 2026-12-17):** the page talks to the api directly, with CORS for `FRONTEND_URL` and an Origin check on the socket (no Next.js proxy). Socket messages are small JSON objects: `delta`, `done`, `error`. The page signs in to the seeded demo shop (`0193a000-0000-7000-8000-000000000001`).

**Not in this slice:** saving messages (F10-1), reconnect and widget rules (F8-2), real answers (F4).

## 2. The skeleton

Skipped: foundation task.

## 3. Build log

### F0-10: Thin slice

- **What changed:** a new `conversations` module with the chat socket at `/api/v1/ws/chat` ([ws.py](../../backend/app/modules/conversations/ws.py)). It checks the Origin and the session cookie, then streams the stub's chunks as `delta` messages and ends with `done`, or sends `error`. The api now allows CORS from `FRONTEND_URL` with cookies. The dashboard has a "Try the chat" page ([ChatPanel.tsx](../../frontend/src/components/ChatPanel.tsx)) that signs in to the seeded demo shop and shows the reply as it arrives.
- **Why this way:** the workspace comes only from the signed cookie, so a page cannot ask for another shop's data. One socket stays open for many questions; a failed answer sends `error` and keeps the socket open, so the page keeps the words already shown.
- **Rejected:** a Next.js proxy (it does not forward WebSockets well, and adds a step to the hot path); plain-text frames (no way to say "finished" or "failed").
- **Bug found while testing:** `.env.example` had `COOKIE_DOMAIN=   # comment`. Docker Compose read the comment as the value, so the cookie got a broken `Domain` and the browser dropped it. The comments are now on their own lines. **Everyone must fix their own `.env` the same way.**
- **Socket message types:** WebSockets are not in OpenAPI, so [chatSocket.ts](../../frontend/src/api/chatSocket.ts) mirrors [schemas.py](../../backend/app/modules/conversations/schemas.py) by hand. Change both together.
- **Tested:** backend 6 new tests (stream, workspace from cookie, no or bad cookie, wrong Origin, engine failure, bad message, CORS); frontend 3 new tests (stream, error note, sign-in failure); by hand in a browser at `/en/dashboard/chat`.
- **Two versions:** Samidul opened PR #21 for the same task first. The team chose this version because it refuses a socket with no cookie, checks the Origin, survives bad messages, and fixes the `.env` cookie bug. PR #21 was closed in favour of this one.
- **Read this file:** [ws.py](../../backend/app/modules/conversations/ws.py), top to bottom, in the order a connection runs.

## 4. Debrief

## Worth revisiting

- **Stage 1 check questions were skipped.** Short answers:
  1. *What happens:* the page sends the question over the open socket; the api checks the Origin and the cookie, reads the workspace from the cookie, and calls the Answer Engine stub; each word comes back as a `delta` message, and the page adds it to the screen.
  2. *Why the cookie:* the cookie is signed by the server, so the page cannot fake it. A `workspace_id` inside the message could be changed by anyone to read another shop's data.
  3. *If it fails:* the api sends an `error` message, so the page keeps the 3 words and shows "something went wrong". Plain text frames could not say this.
- **Slice question was skipped** (what if the api stops while the page is open?). The socket closes, so the page shows "Disconnected. Reload the page to reconnect." and the Send button turns off. You must reload the page; automatic reconnect comes in F8-2.
