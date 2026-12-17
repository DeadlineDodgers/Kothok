# F0-1: Git setup and branch protection, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [ADR-0025: Git flow](../03-decisions/adr/0025-git-flow-main-dev-feature.md) and [CONTRIBUTING.md §2–§7](../../CONTRIBUTING.md) (a foundation task, so no feature design doc) · **Level:** Deep · **Issue:** #2

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton (skipped: foundation task)
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Three people change the same code at the same time, and `main` must always work for the weekly demo. F0-1 sets up the rules (branches, reviews, checks) and makes GitHub and our laptops **enforce** them, so nobody breaks shared code by mistake.

*Figure 1: How one change travels from a laptop to a release.*

```mermaid
flowchart TD
    A[Member's laptop: commit on own branch] --> B[Commit check on laptop]
    B --> C[Push branch, open pull request]
    C --> D[GitHub check of the PR title, plus one teammate's review]
    D --> E[Squash into dev]
    E --> F[Friday: dev into main, tag the release]
```

The laptop check (B) catches bad commit messages before they leave the computer. GitHub (D) blocks any change to `dev` or `main` that skips review.

**Planned files**

```
GitHub settings (not files)
  ruleset protect-dev        dev: PR + 1 approval, squash only, no force-push or delete   (done)
  ruleset protect-main       main: PR + 2 approvals, merge only, no force-push or delete  (done)
  required check check-title added to protect-dev after this PR runs it once              (to do)

Files in this PR
  AGENTS.md                         rule 17: agents never commit, push, open PRs, or credit themselves
  CONTRIBUTING.md                   §12: the member commits; no AI attribution
  .claude/settings.json             blocks git commit/push and gh pr create for Claude Code
  .claude/skills/feature/SKILL.md   /feature proposes commits instead of making them
  .github/pull_request_template.md  checklist box: no AI co-author lines
  scripts/check-commit-msg.sh       also rejects AI attribution lines
  docs/03-decisions/adr/0025-…      status Proposed → Accepted, once all three approve
  docs/traceability.md              NFR-M-04 row: link to this work
  docs/11-learning/F00-1-git-setup.md   this walkthrough
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [CONTRIBUTING.md §2 Branches and §3 Daily workflow](../../CONTRIBUTING.md) | The branch names and the daily commands everyone uses |
| [ADR-0025](../03-decisions/adr/0025-git-flow-main-dev-feature.md) | Why we chose main + dev + short branches, and what we rejected |
| [CONTRIBUTING.md §7 Pull requests](../../CONTRIBUTING.md) | What a reviewer checks, and who reviews whom |

## 2. The skeleton

Skipped: F0-1 is a foundation task (see the `feature` skill).

## 3. Build log

### F0-1: Git setup and branch protection

- **What changed:**
  - GitHub: `dev` is the default branch; rulesets `protect-dev` and `protect-main` are active (made with `gh api …/rulesets`).
  - AI agents may not commit, push, open PRs, or credit themselves: [AGENTS.md](../../AGENTS.md) §3 rule 17, [CONTRIBUTING.md](../../CONTRIBUTING.md) §12, the PR template, the `feature` skill, and [.claude/settings.json](../../.claude/settings.json).
  - [scripts/check-commit-msg.sh](../../scripts/check-commit-msg.sh) also rejects AI attribution lines (`Co-Authored-By: Claude …`, "Generated with …", 🤖).
  - [ADR-0025](../03-decisions/adr/0025-git-flow-main-dev-feature.md) is Accepted; the NFR-M-04 row in [traceability.md](../traceability.md) is filled.
- **Why this way:** rules that only live in a document get forgotten. GitHub blocks unreviewed changes to `dev` and `main`; the laptop hook catches bad messages before they are pushed; the agent's settings stop it before it even tries.
- **Rejected:** paying for GitHub Team (we made the repo public instead, which gives rulesets for free); "Require review from Code Owners" (some paths have one owner, who cannot approve their own PR, so it would block them); a local pre-push hook (GitHub now enforces it, so it adds nothing).
- **Read this file:** [scripts/check-commit-msg.sh](../../scripts/check-commit-msg.sh): one small script checks both your commits (on the laptop) and PR titles (in CI).
- **Still to do after this PR runs once:** add `check-title` as a required status check on `protect-dev`.

## 4. Debrief

### What happened

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| | | |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| | |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | | | |

### Try it yourself

### Worth revisiting

- Stale approvals: a new push after approval removes the approval (`dismiss_stale_reviews_on_push`), so the reviewer sees the final code.
- Why `dev → main` uses a merge commit: squashing there would make `main` and `dev` histories split, and next week's release PR would conflict.
