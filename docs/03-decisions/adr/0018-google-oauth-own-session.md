# ADR-0018: Google OAuth in FastAPI with our own session cookie

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-1.01, FR-1.02, NFR-S-02

## Context
Dashboard users need simple, secure sign-in. Storing passwords adds risk. Roles must stay under our control.

## Decision
FastAPI handles **Google OAuth** (Authlib). After sign-in, the backend creates a **`session` row** in PostgreSQL (storing only the SHA-256 `token_hash`, `user_id`, `workspace_id`, and `expires_at` for instant logout/revocation) and issues the opaque token in an `httpOnly`, `Secure`, `SameSite=Lax` cookie. Online, the cookie is set on the shared parent domain; on a laptop, the dashboard and API both use `localhost`. Roles and workspace membership live in our database.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Google OAuth + own session** | No passwords; roles ours; no extra service | We build the session logic |
| Email + password | Works for everyone | Password storage, resets, more risk |
| Clerk / Auth0 | Ready-made UI | External dependency; free-tier limits |
| Auth.js in Next.js | Easy in frontend | Auth split across two apps |

## Consequences
- **Positive:** simple and secure for the course.
- **Negative:** bank staff may not use Google accounts (TBD-3); a custom domain is required for cookies once the system is online (ADR-0022).

## Verification
Auth tests: sign-in, sign-out, expired session, CSRF (NFR-S-05).
