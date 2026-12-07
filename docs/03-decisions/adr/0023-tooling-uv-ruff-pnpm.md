# ADR-0023: Tooling: uv, ruff, mypy, pytest; pnpm, ESLint, Vitest, Playwright

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-M-02, NFR-M-03

## Context
Three people need identical dependency versions, fast Docker builds, and consistent code style.

## Decision
- Python: **uv** (dependencies + lockfile), **ruff** (lint + format), **mypy** (types), **pytest** + pytest-asyncio.
- TypeScript: **pnpm**, **ESLint** + Prettier, **Vitest**, **Playwright** for end-to-end tests.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **uv + ruff** | Very fast installs; one lint tool; lockfile | Newer tools |
| Poetry + black + flake8 | Well known | Slower; more tools |
| pip + requirements.txt | Simplest | No proper lockfile; drift |
| npm / yarn | Familiar | Slower, larger installs than pnpm |

## Consequences
- **Positive:** reproducible environments; fast CI.
- **Negative:** team members learn uv and pnpm.

## Verification
CI runs all checks on every PR (NFR-M-02).
