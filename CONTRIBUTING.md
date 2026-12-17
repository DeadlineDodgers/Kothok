# Contributing Guide

These rules apply to **every team member and every AI agent** (agents also follow [AGENTS.md](AGENTS.md)). If a rule blocks you, raise it at stand-up and change the rule by PR. Don't quietly skip it.

---

## 1. Golden rules

1. Work on a branch, never directly on `main` or `dev`.
2. Every change reaches `dev` through a **pull request** with **one approval** and **green CI**.
3. **Design before code:** every feature has a reviewed design doc before implementation starts.
4. **Docs change with code:** a PR that changes behaviour updates the docs in the same PR.
5. Small PRs (aim for under ~400 changed lines), merged often.
6. Everything runs in Docker.
7. No secrets in Git, ever.

---

## 2. Branches

| Branch | Purpose | Who merges | Protection |
|---|---|---|---|
| `main` | Released, demo-ready code. Tagged `v0.1`, `v0.2`, `v1.0`… | Weekly release PR from `dev`, or an urgent `hotfix/` PR | PR + 2 approvals + CI; no direct push; no force-push |
| `dev` | Integration branch | Squash-merge of reviewed PRs | PR + 1 approval + CI + up to date; no direct push; no force-push |
| `feature/F<id>-<short-name>` | A piece of a feature | Author, after approval | — |
| `fix/<short-name>` | Bug fix | Author, after approval | — |
| `docs/<short-name>` | Documentation only | Author, after approval | — |
| `chore/<short-name>` | Tooling, CI, dependencies | Author, after approval | — |
| `hotfix/<short-name>` | Urgent fix to `main` | Branch from `main`, PR into `main`, then merge `main` back into `dev` | — |

**Naming:** lowercase, hyphens, short. Examples: `feature/F2-pdf-parser`, `feature/F4-hybrid-search`, `fix/ws-reconnect`, `docs/adr-0007-rls`.

---

## 3. Daily workflow

```bash
# start of the day
git switch dev
git pull

# start a task (one issue = one branch)
git switch -c feature/F2-pdf-parser

# work in small commits
git add -p
git commit -m "feat(sources): parse Bangla PDFs with PyMuPDF"

# stay current, at least daily and before opening a PR
git fetch origin
git rebase origin/dev

# publish and open a PR into dev
git push -u origin feature/F2-pdf-parser
```

- Rebase **only your own** branch. Never rebase `dev` or `main`.
- After a force-push of your own branch (after rebase), use `git push --force-with-lease`, never plain `--force`.
- After merge: delete the branch, `git switch dev && git pull`, start the next branch.

---

## 4. Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/). The rules are **enforced automatically**: a Git hook checks every commit on your machine, and CI checks every PR title (the PR title becomes the squash commit on `dev`).

### 4.1 One-time setup (every member, after cloning)

```bash
bash scripts/setup-git.sh
```

This turns on:
- the **commit template** ([.gitmessage](.gitmessage)): `git commit` (without `-m`) opens your editor with the format, types, scopes, and examples;
- the **commit-msg hook** ([.githooks/commit-msg](.githooks/commit-msg)): rejects a bad message with an explanation;
- `pull.rebase`, `fetch.prune`, and `push.autoSetupRemote`.

The checker itself is [scripts/check-commit-msg.sh](scripts/check-commit-msg.sh); the CI check is [.github/workflows/pr-title.yml](.github/workflows/pr-title.yml). Both use the same rules.

### 4.2 Format

```
<type>(<scope>): <subject>

<optional body: what changed and why, not how; wrap at 72>

Refs: #<issue>
BREAKING CHANGE: <only if an API or shared interface breaks>
```

**Header rules (checked):**
- at most **72 characters**;
- `type` from the list below; `scope` optional but, if present, from the list below;
- `subject` in **imperative mood** ("add", not "added"/"adds"), starts **lowercase**, **no period** at the end;
- `!` after the type/scope marks a breaking change: `feat(answer-engine)!: change answer() signature`.

Messages Git creates itself (`Merge …`, `Revert "…"`, `fixup! …`, `squash! …`) are allowed.

### 4.3 Types

| Type | Use for |
|---|---|
| `feat` | New behaviour |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `test` | Tests only |
| `refactor` | Code change without behaviour change |
| `perf` | Performance / latency improvement |
| `chore` | Tooling, dependencies, housekeeping |
| `build` | Docker, build system |
| `ci` | GitHub Actions workflows |
| `revert` | Undo an earlier commit |

### 4.4 Scopes

| Area | Scopes |
|---|---|
| Backend modules | `auth`, `workspaces`, `sources`, `facts`, `agents`, `answer-engine`, `verification`, `conversations`, `handoffs`, `widgets`, `voice` |
| Backend shared | `providers`, `verticals`, `core`, `db` |
| Frontend | `frontend`, `widget` |
| Infrastructure | `docker`, `ci`, `deploy`, `deps` |
| Docs | `docs`, `adr`, `srs` |
| Other | `benchmark` |

Need a new scope? Add it to `scripts/check-commit-msg.sh`, [.gitmessage](.gitmessage), and this table in one `chore` PR.

### 4.5 Examples

```
feat(answer-engine): run cache, fact lookup and retrieval in parallel
fix(auth): reject expired session cookie
docs(adr): record the email login decision
test(sources): cover legacy Bangla font detection
perf(answer-engine): merge vector and trigram search into one query
build(docker): add healthcheck for seaweedfs
ci: build docker images on main
chore(deps): bump fastapi
```

| ❌ Rejected | Why | ✅ Instead |
|---|---|---|
| `Added login page` | no type; past tense | `feat(frontend): add login page` |
| `fix: Fixed the bug.` | past tense, capital, period | `fix(widgets): reconnect after socket drop` |
| `feat(login): add google sign-in` | unknown scope | `feat(auth): add google sign-in` |
| `update stuff` | no type, vague | `docs(srs): clarify voice latency requirement` |

### 4.6 Good habits
- One logical change per commit; commit small and often on your branch.
- Your branch commits may be messy during work (`fixup!` is fine). The **PR title** is what lands on `dev`, so make it a perfect header.
- Link the issue in the body (`Refs: #12`) or the PR (`Closes #12`).

---

## 5. Issues and the board

- **One issue = one PR-sized task**, created from a template (`.github/ISSUE_TEMPLATE/`).
- Every issue has: a feature label (`F0`…`F12` or `REL`), an area label (`backend`, `frontend`, `widget`, `worker`, `voice`, `docs`, `infra`), one assignee, and acceptance criteria.
- Board columns: **Backlog → This week → In progress → In review → Done**.
- Blocked? Add the `blocked` label and say so at stand-up the same day.

---

## 6. Design before code

| Change | Required before coding |
|---|---|
| New feature or a major part of one | Design doc `docs/04-design/F<id>-<name>.md` merged via a **design PR** reviewed by the other two members |
| Choosing between alternatives (library, pattern, provider, data model) | ADR in `docs/03-decisions/adr/` |
| New or changed API endpoint | **Contract PR**: route signature + Pydantic schemas + stub response, merged first |
| Change to a shared interface (`answer_engine`, `providers`, `core`) | PR reviewed by **all three** members |
| Small bug fix, refactor, tests | Nothing extra |

Templates: [docs/templates/](docs/templates/).

---

## 7. Pull requests

### Before opening
- [ ] Rebased on the latest `dev`
- [ ] `make lint` and `make test` pass locally
- [ ] Tests added or updated for every behaviour change
- [ ] Docs updated (design doc, diagrams, ERD, traceability, ADR if needed)
- [ ] Migration included if the DB changed, with `workspace_id` + RLS policy, and only **one** Alembic head
- [ ] API changed → frontend client regenerated (`make api-client`)
- [ ] New UI text has `bn` and `en` translations
- [ ] No secrets, `.env`, large binaries, or real customer data

### Opening
- Target branch: **`dev`** (only release PRs target `main`).
- Title = a Conventional Commit line, e.g. `feat(sources): crawl JS pages with Playwright fallback`.
- Fill **every** section of the PR template. Link the issue (`Closes #12`).
- Use a **Draft PR** for early feedback.

### Reviewing
- **Rotation:** A's PRs → B, B's PRs → C, C's PRs → A. Rotate the direction every week.
- **Time limit:** within 24 hours; the same day if it blocks someone.
- Reviewer checks, in order:
  1. Does it meet the issue's acceptance criteria and the design doc?
  2. Tenant isolation and security
  3. Tests and docs updated
  4. Latency impact on the hot path
  5. Readability
- Use **"Request changes"** only for real problems; prefix optional comments with `nit:`.
- Review the code, not the person.

### Merging
- `dev`: **Squash and merge** by the author after approval + green CI. The squash message = the PR title.
- `main`: **merge commit** from the weekly release PR, then tag (`git tag v0.1`).
- Delete the branch after merging.

---

## 8. Releases (every Friday)

1. Integration check passes on `dev` (`make reset-db`, full flow).
2. Open PR `dev → main` titled `chore: release vX.Y`, listing the features and known issues.
3. All three members agree after the demo: the author opens the PR and the other two approve it.
4. Merge and tag `vX.Y`. After the server is set up (REL-1), deployment also runs from `main`.

---

## 9. Database migrations

- Only Alembic changes the schema. Never edit the database by hand.
- One migration per PR, with a clear name (`add_vocabulary_term`).
- New business table → `workspace_id`, composite index, and RLS policy in the **same** migration.
- Before opening the PR: `alembic heads` must show **one** head. If another migration merged first, rebase and re-point your `down_revision`.
- Never edit a migration that is already merged to `dev`; write a new one.

---

## 10. Definition of Done (feature)

- [ ] Backend, jobs, and frontend parts merged to `dev`
- [ ] Unit + API tests; isolation test if it touches business data; verification scenarios if it affects answers
- [ ] Design doc reflects what was built; SRS traceability row updated
- [ ] Seed data updated; works after `make reset-db` on a teammate's machine
- [ ] Bangla and English UI text
- [ ] Demonstrated at the weekly demo

---

## 11. Communication

| When | What |
|---|---|
| Daily | Stand-up: done / doing / blocked (10–15 min) |
| Mon, Wed, Fri | Integration check on `dev` (30 min) |
| Weekly | Design review: do docs match code? New ADRs? Risks? (30 min) |
| Friday | Demo + release |

Decisions made in chat or calls are not real until they're written down (issue comment, design doc, or ADR).

---

## 12. AI coding assistants

Team members may use AI assistants. The member who opens the PR is **fully responsible** for every line, as if they wrote it:
- The assistant must follow [AGENTS.md](AGENTS.md); Claude Code loads it automatically through `CLAUDE.md`.
- Build features with the staged workflow (`/feature F8` in Claude Code; other assistants follow [the same file](.claude/skills/feature/SKILL.md)). Don't skip its stops.
- Read and understand all generated code before opening a PR.
- **You commit, push, and open the PR, never the assistant.** Commits and PRs carry only your name. No `Co-Authored-By: <AI>` lines, no "Generated with …" lines, no AI or bot names anywhere in commits, PRs, or issues. The commit-msg hook rejects such lines; if your tool adds them by default, turn that off.
- Never paste secrets or real customer data into an assistant.
