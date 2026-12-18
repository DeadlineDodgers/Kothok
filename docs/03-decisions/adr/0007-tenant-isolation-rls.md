# ADR-0007: Tenant isolation: shared tables + workspace_id + PostgreSQL RLS

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-S-01, FR-6.03; architecture §9.1

## Context
Many businesses share one database. A bank's data reaching a shop's agent would be unacceptable. A single missing `WHERE workspace_id = …` in code must not cause a leak.

## Decision
All business tables have `workspace_id`. PostgreSQL **Row-Level Security** with `FORCE ROW LEVEL SECURITY` filters rows by `current_setting('app.workspace_id')`, set with `SET LOCAL` in every request and job transaction. The application role has no `BYPASSRLS`; migrations use a separate admin role. This includes child tables (`agent_version`, `test_run`, `test_result`, `widget`, `handoff`, `unanswered_question`): they store their own `workspace_id` and do not rely on a parent's. `workspace` itself is filtered by its `id`. If `app.workspace_id` is not set, policies match no rows.

**Finding the workspace before it is known** uses only these narrow paths:
- **Signed-in users:** `app.user_id` is set from the session. An extra read-only policy lets users see their own `membership` rows, the `workspace` rows they belong to, and their own `app_user` row (plus teammates who share a `membership` in the active `app.workspace_id`).
- **Sign-in and session lookup:** `upsert_app_user(p_google_sub, p_email, p_name)` finds or creates the user by Google id and returns only the user id; `resolve_session(p_token_hash)` returns only the user id and active workspace id of a valid, unrevoked session. Both run before `app.user_id` is known.
- **Pending invites at sign-in:** the database function `accept_pending_invites(p_email, p_user_id)` matches pending `invite` rows by email, inserts `membership` rows, and marks `accepted_at` before a workspace is selected.
- **Widgets:** the database function `resolve_widget(public_key)` returns only the widget id, workspace id, and allowed domains.
- **Scheduled jobs:** the database function `list_workspace_ids()` returns only ids; each workspace is then processed in its own tenant session.

These `SECURITY DEFINER` functions use a fixed `search_path` and are owned by a role that cannot log in and has `BYPASSRLS`. The app role may only execute them.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Shared tables + RLS** | Simple; scales to many tenants; database enforces isolation | Every table needs a policy |
| Schema per tenant | Stronger separation | Migrations per schema; messy at scale |
| Database per tenant | Strongest | Heavy to operate; possible Enterprise option later |

## Consequences
- **Positive:** a code bug cannot leak data.
- **Negative:** every migration must add policies; connection handling must use `SET LOCAL`.
- **Follow-up:** CI isolation tests; isolation scenarios in every verification run.

## Verification
CI tests: workspace X reads zero rows of workspace Y on every table; with no workspace set, every business table returns zero rows except a user's own memberships and workspaces; the lookup functions return only the listed columns.
