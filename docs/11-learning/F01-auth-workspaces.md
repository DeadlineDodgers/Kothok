# F1: Auth, Workspaces, and Roles, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Status:** Draft

**Design:** [F01-auth-workspaces.md](../04-design/F01-auth-workspaces.md) · **Level:** Standard

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

Users need to sign in with Google, create a business workspace, and invite teammates with specific roles (`owner`, `staff`, `reviewer`) without ever storing passwords. Every state-changing request checks a CSRF token, and every workspace endpoint checks the user's role before opening a tenant-scoped database transaction.

*Figure 1: How Google sign-in, CSRF, and role checks protect workspace requests.*

```mermaid
flowchart TB
    A[User signs in via Google] --> B[FastAPI sets httpOnly session + CSRF cookies]
    B --> C[Dashboard sends request + X-CSRF-Token]
    C --> D[Check session, CSRF, and workspace role]
    D --> E[Open tenant_session with RLS]
```

*Sign-in creates a session cookie, and every later request checks the session, CSRF token, and workspace role before touching the database.*

**Planned files**

```
docs/04-design/F01-auth-workspaces.md           Feature design doc (F1-1)
backend/app/modules/auth/schemas.py             Auth, session, and switch-workspace schemas (F1-1/F1-2)
backend/app/modules/auth/router.py              Google OAuth, logout, dev-login, /me, switch-workspace
backend/app/modules/workspaces/schemas.py       Workspace, member, and invite schemas (F1-1/F1-3)
backend/app/modules/workspaces/router.py        Workspace CRUD, members, and invites endpoints
backend/app/modules/auth/models.py & service.py Users & sessions models + OAuth/CSRF logic (F1-2)
backend/app/modules/workspaces/models.py        Workspaces, memberships, invites models + RLS (F1-3)
frontend/src/app/[locale]/...                   Sign-in, workspace setup, and members pages (F1-4)
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [F01-auth-workspaces.md](../04-design/F01-auth-workspaces.md) | Full API contract, data model, and security rules for F1. |
| [ADR-0018](../03-decisions/adr/0018-google-oauth-own-session.md) | Explains why we handle Google OAuth in FastAPI with our own cookie. |
| [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) | Explains the narrow `app.user_id` RLS lookup for memberships and workspaces. |

## 2. The skeleton

**Run it:** `cd backend && uv run pytest tests/test_f1_contract.py -v` (or open `http://localhost:8000/docs` after `docker compose up -d --build --wait api`).

*Figure 2: One workspace request through the contract stubs.*

```mermaid
sequenceDiagram
    participant U as Client
    participant M as main.py
    participant A as auth/service.py
    participant W as workspaces/router.py
    U->>M: POST /api/v1/workspaces
    M->>A: current_user() verifies kothok_session
    A-->>W: AuthUserResponse
    W-->>U: 201 WorkspaceRead (stub)
```

**Tour** (in the order the code runs)

1. [backend/app/main.py](../../backend/app/main.py): Mounts `auth_router` and `workspaces_router` under `/api/v1`.
2. [backend/app/modules/auth/schemas.py](../../backend/app/modules/auth/schemas.py): Defines `AuthUserResponse`, `DevLoginRequest`, `SwitchWorkspaceRequest`, and `WorkspaceRole`.
3. [backend/app/modules/auth/router.py](../../backend/app/modules/auth/router.py): Exposes Google OAuth, `/logout`, `/dev-login`, `/me`, and `/switch-workspace`.
4. [backend/app/modules/workspaces/router.py](../../backend/app/modules/workspaces/router.py): Exposes workspace CRUD, members, and invites endpoints returning stub data.

**Still fake:** Google OAuth redirects/callbacks (`F1-2`), DB session revocation & CSRF checks (`F1-2`), and PostgreSQL workspace/membership/invite persistence (`F1-3`).

## 3. Build log

### F1-2: Google sign-in and session cookie
- **What changed:** Added `AppUser` & `Session` models (`auth/models.py`), migration `0002_add_app_user_and_session.py` with `FORCE ROW LEVEL SECURITY` and `SECURITY DEFINER` auth functions, Authlib Google OAuth (`auth/oauth.py`), double-submit CSRF (`verify_csrf`), and tests (`test_google_oauth_and_csrf.py`).
- **Why this way:** Storing only `SHA-256(token)` in `session` enables instant logout revocation without storing raw tokens, and narrow `SECURITY DEFINER` functions resolve sessions before `app.workspace_id` is known.
- **Rejected:** Storing raw tokens in DB; checking OAuth state in memory (breaks across restarts/workers).
- **Read this file:** [backend/app/modules/auth/service.py](../../backend/app/modules/auth/service.py)

### F1-3: Workspaces, roles, invites
- **What changed:** Added `Workspace`, `Membership`, `Invite` models (`workspaces/models.py`), migration `0003_add_workspace_membership_invite.py` (RLS + `create_workspace_for_user`, `accept_pending_invites`, `switch_session_workspace`, updated `resolve_session`), `require_role()`, `user_session()`, `workspaces/service.py`, `409 account_conflict` mapping, and `test_workspaces_api.py`.
- **Why this way:** `create_workspace_for_user` atomically creates the workspace and owner membership, `user_session` uses `app.user_id` for `GET /workspaces`, and `tenant_session` + `FORCE ROW LEVEL SECURITY` isolates all workspace data.
- **Rejected:** Allowing direct `INSERT` on `workspace` without an owner membership; trusting `{workspace_id}` in URL paths without matching the active session.
- **Read this file:** [backend/app/modules/workspaces/service.py](../../backend/app/modules/workspaces/service.py)

### F1-4: Sign-in, workspace and members pages
- **What changed:** Added `credentials: "include"` + `kothok_csrf` `X-CSRF-Token` middleware in `api/client.ts`, `/sign-in` (`SignInCard`), `/workspaces/new` (`WorkspaceCreateForm`), `/settings/members` (`MembersManager`), `WorkspaceSwitcher` in `DashboardShell`, `en`/`bn` translations, and Vitest component tests.
- **Why this way:** Attaching `X-CSRF-Token` once in `openapi-fetch` middleware ensures every mutating API call includes the double-submit cookie without duplicating header logic across forms, and all user-facing strings use `next-intl` keys (`en` + `bn`).
- **Rejected:** Reading cookies or calling `fetch` directly inside individual components (bypasses generated types and CSRF middleware).
- **Read this file:** [frontend/src/api/client.ts](../../frontend/src/api/client.ts)

## 4. Debrief

### What happened

*Figure 3: The finished F1 sign-in, CSRF, role, and RLS flow.*

```mermaid
flowchart TB
    A[User signs in with Google or Dev Login] --> B[FastAPI verifies user and accepts pending invites]
    B --> C[Server stores hashed session and sets cookies]
    C --> D[Frontend sends mutating requests with CSRF header]
    D --> E[FastAPI checks session, CSRF, and workspace role]
    E --> F[Database runs query inside tenant_session RLS]
```

*Every request passes session, CSRF, and role checks before opening a tenant-isolated PostgreSQL transaction.*

Compared to the Stage 2 skeleton, `F1-2`, `F1-3`, and `F1-4` replaced every stub with real PostgreSQL persistence (`app_user`, `session`, `workspace`, `membership`, `invite`), `FORCE ROW LEVEL SECURITY` policies, `auth_definer`-owned `SECURITY DEFINER` helpers, double-submit CSRF protection, and localized (`bn`/`en`) Next.js pages (`/sign-in`, `/workspaces/new`, `/settings/members`, and `WorkspaceSwitcher`).

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| Opaque hashed session tokens (`SHA-256`) in PostgreSQL | Instant logout/revocation without storing raw tokens in DB | One fast `resolve_session` DB lookup per request |
| Narrow `SECURITY DEFINER` functions owned by `auth_definer` | Resolves sessions and creates first workspace+owner atomically before `app.workspace_id` is set | Must maintain strict `REVOKE ALL ... FROM PUBLIC` and `SET search_path = pg_catalog, public` |
| Double-submit `kothok_csrf` cookie + `X-CSRF-Token` header | Stops cross-site `POST`/`PATCH`/`DELETE` requests even with `SameSite=Lax` | Frontend `apiClient` must include `credentials: "include"` and attach the header on mutations |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| `401` after sign-in or `resolve_session` returns empty | [backend/app/modules/auth/service.py](../../backend/app/modules/auth/service.py) and [0002_add_app_user_and_session.py](../../backend/alembic/versions/0002_add_app_user_and_session.py) |
| `403` `CSRF token missing or invalid` on `POST`/`PATCH` | [frontend/src/api/client.ts](../../frontend/src/api/client.ts) (`csrfMiddleware`) and `verify_csrf` in [backend/app/modules/auth/service.py](../../backend/app/modules/auth/service.py) |
| `400 last_owner` or role permission error on `/members` | [backend/app/modules/workspaces/service.py](../../backend/app/modules/workspaces/service.py) and [MembersManager.tsx](../../frontend/src/components/MembersManager.tsx) |
| `503` on Google OAuth login | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` in `.env` and [backend/app/modules/auth/oauth.py](../../backend/app/modules/auth/oauth.py) |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [F01-auth-workspaces.md](../04-design/F01-auth-workspaces.md) (§3 User flow & §5 Data model) | Shows the full auth, role matrix, and RLS design. | 5 |
| 2 | [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) | Explains why `app.user_id` is narrow and `FORCE ROW LEVEL SECURITY` stays enabled. | 4 |
| 3 | [backend/app/modules/auth/service.py](../../backend/app/modules/auth/service.py) (`require_role` & `verify_csrf`) | Shows how every endpoint checks session, CSRF, and role. | 5 |
| 4 | [backend/app/modules/workspaces/service.py](../../backend/app/modules/workspaces/service.py) (`update_member_role`) | Shows last-owner protection and workspace-scoped queries. | 4 |
| 5 | [frontend/src/api/client.ts](../../frontend/src/api/client.ts) (`csrfMiddleware`) | Shows how the frontend sends cookies and `X-CSRF-Token`. | 3 |

### Try it yourself

Open [frontend/src/components/WorkspaceCreateForm.tsx](../../frontend/src/components/WorkspaceCreateForm.tsx) and check how `"Asia/Dhaka"` is set as the default timezone; try adding a second timezone option (e.g. `"UTC"`) to a `<select>` in `en.json` + `bn.json`, run `pnpm test` in `frontend`, and undo with `git checkout -- frontend/`.

### Worth revisiting

- How `app.user_id` allows `GET /api/v1/workspaces` to list a user's own workspaces without bypassing RLS (ADR-0007).
- How double-submit `kothok_csrf` + `X-CSRF-Token` stops cross-site state-changing requests (`NFR-S-05`).
- Why `GET /api/v1/workspaces` returns `401` when unauthenticated (`current_user`), and why `POST /api/v1/workspaces` returns a `201` stub without writing to DB until `F1-3`.
- How `accept_pending_invites` (`SECURITY DEFINER`) turns pending email invites into real `membership` rows when the invited user signs in (`F1-3`).
- How the last-owner guard (`400 last_owner`) prevents a workspace from being left with zero owners (`F1-3` / `F1-4`).
