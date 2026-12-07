# ADR-0014: arq for background jobs

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-R-02; architecture §6.8

## Context
Crawling, extraction, embedding, test runs, and grading take seconds to minutes and must not run inside requests.

## Decision
Use **arq** (asyncio, Redis-based) with separate queues (`ingest`, `extract`, `embed`, `tests`, `grade`) and arq cron as the scheduler. Jobs are idempotent and retried with backoff.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **arq** | Async like FastAPI; small; easy to learn | Smaller ecosystem |
| Celery | Powerful, popular | Heavier, sync-first, more setup |
| RQ | Very simple | Sync only; weaker scheduling |

## Consequences
- **Positive:** same async code style everywhere.
- **Negative:** fewer built-in monitoring tools; progress tracked in Redis ourselves. arq is in **maintenance-only mode** (checked 2026-12-07): acceptable for the course, reviewed before real pilots (R-16).

## Verification
Jobs survive worker restarts without duplicate results (NFR-R-02 test).
