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
| `main` | Released, demo-ready code. Tagged `v0.1`, `v0.2`, `v1.0`… | Weekly release PR from `dev` | PR + 1 approval + CI; no direct push; no force-push |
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

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <summary in imperative, ≤ 72 chars>

<optional body: what and why, not how>

Refs: #<issue>
```

| Type | Use for |
|---|---|
| `feat` | New behaviour |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `test` | Tests only |
| `refactor` | Code change without behaviour change |
| `perf` | Performance / latency improvement |
| `chore` | Tooling, dependencies, CI |
| `build` | Docker, build system |

**Scopes:** module or area names: `auth`, `workspaces`, `sources`, `facts`, `agents`, `answer-engine`, `verification`, `conversations`, `handoffs`, `widgets`, `voice`, `providers`, `core`, `frontend`, `widget`, `docker`, `ci`, `docs`.

**Examples:**
```
feat(answer-engine): run cache, fact lookup and retrieval in parallel
fix(auth): reject expired session cookie
docs(adr): add ADR-0007 tenant isolation with RLS
perf(retrieval): merge vector and trigram search into one query
```

---

## 5. Issues and the board

- **One issue = one PR-sized task**, created from a template (`.github/ISSUE_TEMPLATE/`).
- Every issue has: a feature label (`F1`…`F12`), an area label (`backend`, `frontend`, `widget`, `worker`, `voice`, `docs`, `infra`), one assignee, and acceptance criteria.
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
2. Open PR `dev → main` titled `release: v0.X`, listing the features and known issues.
3. All three members approve after the demo.
4. Merge, tag `v0.X`, deployment runs from `main`.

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
- Read and understand all generated code before committing it.
- Never paste secrets or real customer data into an assistant.
