# ADR-0001: Record architecture decisions as ADRs

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** CONVENTIONS.md §5, ADR-0024

## Context
Around 25 design decisions were made in planning conversations. Without a written record, the reasons are lost, decisions get re-argued, and evaluators can't see how the design was reasoned.

## Decision
Every decision between real alternatives is recorded as a short ADR in `docs/03-decisions/adr/`, using the template in `docs/templates/adr.md`. Accepted ADRs are never edited; a change of mind is a new ADR that supersedes the old one.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **ADRs in the repo** | Versioned, reviewed in PRs, close to code | Discipline needed |
| Decisions only in architecture.md | One file | No history of *why* or *when*; edits erase old reasoning |
| Chat / meeting notes | No effort | Unsearchable, lost |

## Consequences
- **Positive:** reasons survive; changes are deliberate; the course report can cite them.
- **Negative:** ~15 minutes per decision.
- **Follow-up:** backfill ADR-0002 to ADR-0025; PR template asks "ADR needed?".

## Verification
Weekly design review checks that new decisions have ADRs.
