# F1: Auth, Workspaces, and Roles, Design

**Version:** 0.3 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Reviewers:** Md Hasan Jamil (A), Muhammad Rahatul Islam (C) · **Status:** In review

## 1. Summary

This feature lets dashboard users sign in with Google (without passwords), create and switch between business workspaces, and invite team members with `owner`, `staff`, or `reviewer` roles. Every API request verifies the user's session cookie, CSRF token, and workspace role before opening a tenant-scoped database transaction.

## 2. Requirements covered

| ID | Requirement (short) |
|---|---|
| FR-1.01 | Sign in with a Google account |
| FR-1.02 | `httpOnly` + `Secure` + `SameSite=Lax` session cookie and sign out |
| FR-1.03 | Create a workspace (name, website URL, vertical, languages, timezone) |
| FR-1.04 | Support workspace roles: `owner`, `staff`, `reviewer` |
| FR-1.05 | Owner invites members by email and assigns or changes roles |
| FR-1.06 | Check user's role in the workspace on every API request |
| FR-1.07 | Switch between workspaces when a user belongs to several |
| FR-1.08 | Development-only sign-in stub disabled when `APP_ENV=production` *(built in F0-9)* |
| NFR-S-01 | PostgreSQL RLS isolation, including narrow `app.user_id` lookup (ADR-0007) |
| NFR-S-02 | Never store user passwords |
| NFR-S-05 | CSRF protection on state-changing dashboard requests |

**Out of scope:** Email/SSO login for bank staff without Google accounts (tracked as TBD-3), email delivery of invite links (invites are stored in DB and accepted on sign-in).

## 3. User flow

1. User opens `/en/sign-in` (or `/bn/sign-in`) and clicks **Sign in with Google** (or **Dev Login** locally).
2. Backend redirects to Google OAuth, verifies the callback, calls `upsert_app_user(google_sub, email, name)`, calls `accept_pending_invites(email, user_id)`, creates a `session` row, and sets an `httpOnly` session cookie + readable `kothok_csrf` cookie.
3. User lands on `/dashboard`:
   - If they have no workspace, they create one (`/workspaces/new`: name, website URL, vertical, languages, timezone) and automatically become its `owner`.
   - If they belong to multiple workspaces, they can switch active workspace from the workspace switcher.
4. On `/settings/members`, an `owner` can invite a teammate by email and role, or change an existing member's role.

### Role permission matrix (`FR-1.04`–`FR-1.06`)

Every workspace-scoped endpoint checks the caller's role via `Depends(require_role(...))`:

| Action | `owner` | `staff` | `reviewer` |
|---|---|---|---|
| View workspace, sources, facts, agent, tests | Yes | Yes | Yes |
| Add or delete sources, manual notes, vocabulary (`FR-2.01`, `FR-2.06`, `FR-2.07`) | Yes | Yes | No |
| Re-crawl a website source (`FR-12.01`) | Yes | No | No |
| Approve, edit, or reject facts and source text (`FR-3.05`, `FR-3.08`) | Yes | No | Yes |
| Edit agent settings, restore a version (`FR-5.02`, `FR-5.04`) | Yes | No | No |
| Add custom scenarios, override a verdict (`FR-6.04`, `FR-7.04`) | Yes | No | Yes |
| Run verification and view reports (`F6`–`F7`) | Yes | Yes | Yes |
| Publish an agent version (`FR-8.02`); reviewer approval required by bank/Islamic packs (`FR-7.06`) | Yes | No | Gives the required approval |
| Invite members and change roles (`FR-1.05`) | Yes | No | No |

Staff add content but never approve it, so the person who adds a fact is not the person who checks it.

## 4. API contract

All routes live under `/api/v1`.

| Method | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| GET | `/auth/google/login` | — | 302 redirect to Google | Public |
| GET | `/auth/google/callback` | `?code=&state=` | 302 redirect to dashboard + cookies | Public (OAuth state) |
| POST | `/auth/dev-login` | `DevLoginRequest` | `AuthUserResponse` + cookies | Public (non-prod only, FR-1.08) |
| POST | `/auth/logout` | — | `204 No Content` (clears cookies) | Signed-in + CSRF |
| GET | `/auth/me` | — | `AuthUserResponse` | Signed-in |
| POST | `/auth/switch-workspace` | `SwitchWorkspaceRequest` | `AuthUserResponse` + updated cookie | Signed-in member + CSRF |
| GET | `/workspaces` | — | `list[WorkspaceRead]` | Signed-in |
| POST | `/workspaces` | `WorkspaceCreate` | `WorkspaceRead` (`201`) | Signed-in + CSRF |
| GET | `/workspaces/{workspace_id}` | — | `WorkspaceRead` | Member (`owner`/`staff`/`reviewer`) |
| GET | `/workspaces/{workspace_id}/members` | — | `list[MemberRead]` | Member |
| POST | `/workspaces/{workspace_id}/invites` | `InviteCreate` | `InviteRead` (`201`) | `owner` + CSRF |
| PATCH | `/workspaces/{workspace_id}/members/{user_id}` | `MemberRoleUpdate` | `MemberRead` | `owner` + CSRF |

**Error codes:** `unauthorized` (401), `forbidden` (403, wrong role or missing/invalid CSRF token), `not_found` (404), `conflict` (409, duplicate invite/member), `validation_error` (422).

## 5. Data model changes

```mermaid
erDiagram
    APP_USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ INVITE : has
    APP_USER ||--o{ SESSION : owns
```

*(Singular table names match `architecture.md` §9.2 and `ADR-0007`.)*

- **`app_user`**: `id` (UUIDv7 PK), `email` (unique, lowercase), `name`, `google_sub` (unique), `created_at`, `updated_at`.
- **`workspace`**: `id` (UUIDv7 PK), `name`, `website_url`, `vertical` (`ecommerce` | `bank` | `islamic`), `languages` (`text[]`, `"bn"` / `"en"`), `timezone`, `created_at`, `updated_at`.
- **`membership`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL FK), `user_id` (UUID NOT NULL FK), `role` (`owner` | `staff` | `reviewer`), `created_at`, `updated_at`. Unique `(workspace_id, user_id)`.
- **`invite`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL FK), `email`, `role`, `invited_by` (UUID FK), `accepted_at` (nullable), `created_at`, `updated_at`. Unique `(workspace_id, email)`.
- **`session`**: `id` (UUIDv7 PK), `user_id` (UUID NOT NULL FK), `workspace_id` (UUID nullable), `token_hash` (unique SHA-256), `expires_at`, `revoked_at` (nullable), `created_at`.
- **RLS policies (`FORCE ROW LEVEL SECURITY` on all 5 tables):**
  - `app_user`: read-only `id = NULLIF(current_setting('app.user_id', true), '')::uuid` OR `EXISTS (SELECT 1 FROM membership m WHERE m.user_id = app_user.id AND m.workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)`.
  - `workspace`: `id = NULLIF(current_setting('app.workspace_id', true), '')::uuid` OR (read-only) `EXISTS (SELECT 1 FROM membership m WHERE m.workspace_id = workspace.id AND m.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)`.
  - `membership`: `workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid` OR (read-only) `user_id = NULLIF(current_setting('app.user_id', true), '')::uuid`.
  - `invite`: `workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid`.
  - `session`: `user_id = NULLIF(current_setting('app.user_id', true), '')::uuid` (resolved via `resolve_session(token_hash)` `SECURITY DEFINER` on sign-in/request auth).
- **Migrations:** Added in `F1-2` (`add_app_user_and_session`) and `F1-3` (`add_workspace_membership_invite`). If another feature merges a migration first, rebase and re-point `down_revision` so `alembic heads` stays at one head (`AGENTS.md` rule 11).

## 6. Behaviour

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as FastAPI
    participant G as Google OAuth
    participant D as Postgres (RLS)
    U->>A: GET /auth/google/login
    A-->>U: 302 Google (with signed state cookie)
    U->>G: Sign in and consent
    G-->>U: 302 /auth/google/callback?code=...
    U->>A: GET /auth/google/callback
    A->>G: Exchange code for ID token
    A->>D: upsert_app_user(), accept_pending_invites(), insert session
    A-->>U: Set httpOnly session + CSRF cookies, 302 /dashboard
```

## 7. Jobs and processes

All F1 work runs in the `api` process (short DB queries and OAuth HTTP calls via Authlib / shared `httpx.AsyncClient`). No background `worker` jobs needed.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| Invalid or expired OAuth `state` | Reject callback with `400` / redirect to sign-in with error code |
| User signs in with pending invite email | `accept_pending_invites(email, user_id)` (`SECURITY DEFINER`) inserts `membership` and sets `accepted_at` |
| Last `owner` tries to demote themselves | Reject with `400 bad_request` so a workspace always has at least one `owner` |
| Missing or mismatched `X-CSRF-Token` on `POST`/`PATCH`/`DELETE` | Reject with `403 forbidden` (`NFR-S-05`) |
| Google OAuth unavailable or `GOOGLE_CLIENT_ID` unset | Return `503` on `/auth/google/login` (use `/auth/dev-login` locally) |

## 9. Security and tenant isolation

- **No passwords (`NFR-S-02`):** Authentication is Google OAuth only (plus `dev-login` disabled in production).
- **Session cookies (`FR-1.02`, `ADR-0018`):** `httpOnly=True`, `SameSite="lax"`, `secure=(app_env == "production")`. Opaque random token stored hashed (`SHA-256` `token_hash`) in `session` so logout/revocation is immediate.
- **CORS & CSRF (`NFR-S-05`):** CORS `allow_headers` includes `X-CSRF-Token` (`main.py`). Double-submit cookie (`kothok_csrf`, readable by frontend JS) checked against `X-CSRF-Token` header on all cookie-authenticated state-changing endpoints.
- **RLS (`NFR-S-01`, ADR-0007):** `app.user_id` is set only for user-level lookups (`GET /workspaces`, `switch-workspace`, `app_user` self-row); `accept_pending_invites` and `resolve_session` are narrow `SECURITY DEFINER` functions. All workspace-scoped endpoints verify membership + role and open `tenant_session(workspace_id)`.

## 10. Latency impact

Does not touch the Answer Engine hot path. Session lookup is one indexed query on `session.token_hash`.

## 11. Dependencies and stubs

- **Depends on:** `F0-10` (done), `core/db.py` (`tenant_session`, `Base`, `uuid7`).
- **Stub/seed data:** `backend/scripts/seed.py` seeds the demo shop (`0193a000-0000-7000-8000-000000000001`). Contract stubs use that same `DEMO_SHOP_ID` until `F1-3` persists workspaces in PostgreSQL.
- **Provides to others:** `current_user`, `require_role(...)`, `workspace` / `membership` tables for `F2`, `F3`, `F5`, `F6`, `F10`.

## 12. Test plan

| Level | What |
|---|---|
| Unit | Session token hashing, CSRF verification, last-owner guard, role hierarchy |
| API | Google OAuth callback (mocked Authlib), dev-login disabled in prod, logout, workspace CRUD, role checks, CSRF rejection |
| Isolation | Workspace A cannot read/modify Workspace B's `workspace`, `membership`, `invite`, or `app_user`; `app.user_id` only sees own memberships |
| Frontend / E2E | Vitest tests for sign-in, workspace creation form, and members table (`en` & `bn`) |

## 13. Open questions

- [x] **Google OAuth library:** Decided by `ADR-0018` — use **Authlib** in FastAPI (`F1-2`).
