# ADR-0025: Git flow: main ← dev ← feature branches; squash merge

**Status:** Accepted · **Date:** 2026-12-01 (accepted 2026-12-17)  
**Deciders:** `@j-ami-l`, `@cmidul`, `@islamrahat`: accepted when all three approve the F0-1 pull request (issue #2)  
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

Implemented in F0-1 (issue #2) as GitHub rulesets: `protect-dev` (PR, 1 approval, stale approvals dismissed, squash only, linear history, no force-push or deletion) and `protect-main` (PR, 2 approvals, merge commit only, no force-push or deletion). Walkthrough: [F00-1-git-setup.md](../../11-learning/F00-1-git-setup.md).
