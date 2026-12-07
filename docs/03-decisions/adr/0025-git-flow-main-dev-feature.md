# ADR-0025: Git flow: main ← dev ← feature branches; squash merge

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** CONTRIBUTING.md §2–§8

## Context
Three people work in parallel on full-stack features. `main` must always be demo-ready.

## Decision
`main` (releases, tagged weekly) ← `dev` (integration) ← short-lived `feature/F<id>-<name>`, `fix/`, `docs/`, `chore/` branches. An urgent fix to a release uses a `hotfix/` branch from `main`, merged back into `dev`. PRs into `dev` need one approval and green CI and are **squash-merged**. Weekly release PRs merge `dev` into `main` with a merge commit and a tag. `main` and `dev` are protected.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **main + dev + feature branches** | Stable demo branch; integration space; clear history | One extra branch to keep in sync |
| Trunk-based (main only) | Simplest | Risky for a weekly demo with three learners |
| Full Git Flow (long-lived release branches) | Formal | Too heavy for three weeks |

## Consequences
- **Positive:** `main` always works; small reviewed changes.
- **Negative:** release PR each week.

## Verification
Branch protection enabled; no direct pushes in history.
