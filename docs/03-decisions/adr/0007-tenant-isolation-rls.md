# ADR-0007: Tenant isolation: shared tables + workspace_id + PostgreSQL RLS

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@jamil`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-S-01, FR-6.03

## Context
Many businesses share one database. A bank's data reaching a shop's agent would be unacceptable. A single missing `WHERE workspace_id = …` in code must not cause a leak.

## Decision
All business tables have `workspace_id`. PostgreSQL **Row-Level Security** with `FORCE ROW LEVEL SECURITY` filters rows by `current_setting('app.workspace_id')`, set with `SET LOCAL` in every request and job transaction. The application role has no `BYPASSRLS`; migrations use a separate admin role.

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
CI test: workspace X reads zero rows of workspace Y on every table.
