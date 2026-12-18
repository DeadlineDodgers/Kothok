# F1: Auth, Workspaces, and Roles, Design

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Reviewers:** Md Hasan Jamil (A), Muhammad Rahatul Islam (C) · **Status:** Draft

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

**Out of scope:** Email/SSO login for bank staff without Google accounts (tracked as TBD-3), email delivery of invite links (invites are stored in DB and accepted on sign-in or via invite token).

## 3. User flow

1. User opens `/en/sign-in` (or `/bn/sign-in`) and clicks **Sign in with Google** (or **Dev Login** locally).
2. Backend redirects to Google OAuth, verifies the callback, upserts the `users` row, accepts any pending email invites, and sets an `httpOnly` session cookie + readable `kothok_csrf` cookie.
3. User lands on `/dashboard`:
   - If they have no workspace, they create one (`/workspaces/new`: name, website URL, vertical, languages, timezone) and automatically become its `owner`.
   - If they belong to multiple workspaces, they can switch active workspace from the workspace switcher.
4. On `/settings/members`, an `owner` can invite a teammate by email and role, or change an existing member's role.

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
    USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ INVITE : has
    USER ||--o{ SESSION : owns
```

- **`users`**: `id` (UUIDv7 PK), `email` (unique, lowercase), `name`, `google_sub` (unique), `created_at`, `updated_at`.
- **`workspaces`**: `id` (UUIDv7 PK), `name`, `website_url`, `vertical` (`ecommerce` | `bank` | `islamic`), `languages` (`text[]`), `timezone`, `created_at`, `updated_at`.
- **`memberships`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL FK), `user_id` (UUID NOT NULL FK), `role` (`owner` | `staff` | `reviewer`), `created_at`, `updated_at`. Unique `(workspace_id, user_id)`.
- **`invites`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL FK), `email`, `role`, `invited_by` (UUID FK), `accepted_at` (nullable), `created_at`, `updated_at`. Unique `(workspace_id, email)`.
- **`sessions`**: `id` (UUIDv7 PK), `user_id` (UUID NOT NULL FK), `workspace_id` (UUID nullable), `token_hash` (unique), `expires_at`, `revoked_at` (nullable), `created_at`.
- **`workspace_id` + RLS policy:**
  - `workspaces`: `FORCE ROW LEVEL SECURITY`; policy allows rows where `id = current_setting('app.workspace_id', true)::uuid` OR (read-only) `EXISTS` in `memberships` for `app.user_id` (ADR-0007 narrow path).
  - `memberships` & `invites`: `FORCE ROW LEVEL SECURITY`; policy filters by `workspace_id = current_setting('app.workspace_id', true)::uuid` (plus read-only `user_id = current_setting('app.user_id', true)::uuid` on `memberships`).
- **Migrations:** `0002_add_users_and_sessions` (F1-2), `0003_add_workspaces_memberships_invites` (F1-3).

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
    A->>D: Upsert user, accept invites, create session
    A-->>U: Set httpOnly session + CSRF cookies, 302 /dashboard
```

## 7. Jobs and processes

All F1 work runs in the `api` process (short DB queries and OAuth HTTP calls via shared `httpx.AsyncClient`). No background `worker` jobs needed.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| Invalid or expired OAuth `state` | Reject callback with `400` / redirect to sign-in with error code |
| User signs in with pending invite email | Automatically create `memberships` row and mark `invites.accepted_at` |
| Last `owner` tries to demote themselves | Reject with `400 bad_request` so a workspace always has at least one `owner` |
| Missing or mismatched `X-CSRF-Token` on `POST`/`PATCH`/`DELETE` | Reject with `403 forbidden` (`NFR-S-05`) |
| Google OAuth unavailable or `GOOGLE_CLIENT_ID` unset | Return `503` on `/auth/google/login` (use `/auth/dev-login` locally) |

## 9. Security and tenant isolation

- **No passwords (`NFR-S-02`):** Authentication is Google OAuth only (plus `dev-login` disabled in production).
- **Session cookies (`FR-1.02`):** `httpOnly=True`, `SameSite="lax"`, `secure=(app_env == "production")`. Session token is stored hashed (`SHA-256`) in `sessions` so logout/revocation works immediately.
- **CSRF (`NFR-S-05`):** Double-submit cookie (`kothok_csrf`, readable by frontend JS) checked against `X-CSRF-Token` header on all cookie-authenticated state-changing endpoints.
- **RLS (`NFR-S-01`, ADR-0007):** `app.user_id` is set only for `GET /workspaces` and `switch-workspace`; all workspace-scoped endpoints verify membership + role and open `tenant_session(workspace_id)`. Isolation tests prove Workspace A cannot see Workspace B's memberships or invites.

## 10. Latency impact

Does not touch the Answer Engine hot path. Session lookup is one indexed query by `token_hash` (or signed JWT + revocation check).

## 11. Dependencies and stubs

- **Depends on:** `F0-10` (done), `core/db.py` (`tenant_session`, `Base`, `uuid7`).
- **Stub/seed data:** `backend/scripts/seed.py` will be updated in `F1-3` to seed the demo user and demo shop workspace in PostgreSQL.
- **Provides to others:** `current_user`, `require_role(...)`, `workspaces` / `memberships` tables for `F2`, `F3`, `F5`, `F6`, `F10`.

## 12. Test plan

| Level | What |
|---|---|
| Unit | Session token hashing, CSRF verification, last-owner guard, role hierarchy |
| API | Google OAuth callback (mocked `httpx`), dev-login disabled in prod, logout, workspace CRUD, role checks, CSRF rejection |
| Isolation | Workspace A cannot read/modify Workspace B's `workspaces`, `memberships`, or `invites`; `app.user_id` only sees own memberships |
| Frontend / E2E | Vitest tests for sign-in, workspace creation form, and members table (`en` & `bn`) |

## 13. Open questions

- [ ] Confirm `authlib` vs lightweight `httpx` OAuth2 + ID token verification for Google OAuth (both avoid extra heavy deps; `httpx` is already in `backend`? No, `httpx` is in `dev` group — we will move `httpx` or add `authlib` in `F1-2`).
