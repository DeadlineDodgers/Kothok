# Team Workflow Plan: 3 Members, Feature-Wise, Full-Stack

**Version:** 1.0 · 1 December 2026
**Based on:** [architecture.md](../02-architecture/architecture.md) (v1.1), [feature-plan.md](feature-plan.md), [blueprint.md](blueprint.md) v3.0 · **Rules:** [CONTRIBUTING.md](../../CONTRIBUTING.md) and [AGENTS.md](../../AGENTS.md) take precedence over this plan
**Team:** Md Hasan Jamil (C243029) · Muhammad Rahatul Islam (C243007) · Md Samidul Islam (C243008)

---

## 1. Principles

1. **Feature-wise, full-stack ownership.** Each member owns whole features end to end: database migration, backend API, worker jobs, frontend pages, and tests. Nobody is "only frontend" or "only backend".
2. **Contract first.** Before two people build against each other, the API schema or Python interface is agreed and merged first. Then both sides build in parallel.
3. **Never blocked by another feature.** Every shared dependency has a **stub or seed data** from day 2, so you can build your feature before the real one is finished.
4. **Small PRs, merged often.** A PR should be reviewable in about 20 minutes (aim for under ~400 changed lines). Long-lived branches cause the worst merge conflicts.
5. **Everyone reviews everyone.** Each PR needs one approval from a teammate; review rotates so everyone learns the whole system.
6. **Docker is the only way to run the project.** If it works only on your laptop outside Docker, it doesn't work.

---

## 2. Roles

Members are labelled **A, B, C** below. Each member owns one *track*, but every track contains frontend and backend work.

| Member | Track | Features owned (full-stack) | Also responsible for |
|---|---|---|---|
| **A**: Md Hasan Jamil (`@jamil`) | **Data pipeline** | F2 Sources & ingestion · F3 Facts & approval · F10 Conversations, handoff & dashboard · F12 Change detection & retest | Docker Compose, CI pipeline, database migrations rules |
| **B**: Md Samidul Islam (`@cmidul`) | **Conversation runtime** | F1 Auth, workspaces & RLS · F4 Answer Engine & test chat · F8 Chat widget · F9 Voice | Security review, Langfuse tracing setup |
| **C**: Muhammad Rahatul Islam (`@islamrahat`) | **Agent & verification** | F11 Bangla benchmark · F5 Agent builder & vertical packs · F6 Test generation & simulation · F7 Grading, Readiness Score & report | Frontend shell & design system, provider abstraction |

Every member also does: code reviews, writing tests for their features, and documentation for their features.

---

## 3. Feature List and Dependencies

| ID | Feature | Owner | Backend work | Frontend work | Depends on | Unblocked early by |
|---|---|---|---|---|---|---|
| F0 | Foundation | **All** | Repo, Compose, DB base, CI, provider interfaces | Next.js shell, layout, API client | — | — |
| F1 | Auth (Google OAuth), workspaces, roles, RLS | B | OAuth, session JWT, membership, RLS policies, `SET LOCAL` middleware | Sign-in, workspace create (vertical, languages), members page | F0 | Dev login stub (Day 2) |
| F2 | Sources & ingestion + vocabulary | A | Source CRUD, MinIO upload, crawler (httpx → Playwright), parsers, chunker, `ingest` jobs | Sources page, upload, status list, vocabulary page | F0, F1 | Dev login stub |
| F3 | Facts & approval | A | Extraction jobs, missing/conflict detection, approve/edit API | Fact review page, reviewer view | F2 | **Seed chunks** fixture |
| F4 | Answer Engine & test chat | B | Cache, fact lookup, hybrid search, rerank, generation, `embed` jobs, chat API | Dashboard test chat with sources | F0, F3 | **Seed facts + chunks** fixture |
| F5 | Agent builder & vertical packs | C | Agent versions, config schema, 3 vertical packs | Agent settings page (name, tone, voice, languages, greeting) | F1 | Seed workspace |
| F6 | Test generation & simulation | C | Scenario generator, simulated caller, `tests` jobs | Scenario list, run tests button, progress | F4, F5 | **Answer Engine stub** |
| F7 | Grading, Readiness Score & report | C | Grader, scoring, gates, report file, `grade` jobs | Readiness page, failure details, report download | F6 | Fake test results fixture |
| F8 | Chat widget | B | Widget config, allowed domains, WebSocket chat | `agent.js` bundle, embed code page, widget settings | F4 | Answer Engine stub |
| F9 | Voice | B | LiveKit agent worker, token endpoint, STT/TTS providers | Voice mode in widget | F4, F8, F11 | Hosted STT/TTS default |
| F10 | Conversations, handoff & dashboard | A | Conversation storage, handoff tickets, email notify, unanswered questions, stats API | Conversations page, handoff list, analytics cards | F4, F8 | Seed conversations fixture |
| F11 | Bangla benchmark | C | Benchmark scripts, test set, results | Results table in `docs/` | F0 | — |
| F12 | Change detection & retest (basic) | A | Re-crawl, page hash diff, fact diff, trigger test run | Change review page | F2, F3, F6 | — |

### Dependency picture

```
F0 ─► F1 ─► F2 ─► F3 ─► F4 ─┬─► F6 ─► F7
          │                 ├─► F8 ─► F9
          └─► F5 ───────────┘    └─► F10
F11 (benchmark) ─► provider choice for F4 / F9
F2 + F3 + F6 ─► F12
```

Stubs and fixtures break the chain so all three can work from Day 3 (Section 6).

---

## 4. Version Control (Git + GitHub)

### 4.1 Branches

| Branch | Purpose | Rules |
|---|---|---|
| `main` | Always demo-ready; only tested releases | Protected. Only receives PRs from `dev`. Tagged `v0.1`, `v0.2`, … |
| `dev` | Integration branch; everyone's work meets here | Protected. PR required, 1 approval, CI green, branch up to date |
| `feature/F<id>-<short-name>` | One piece of a feature | Created from `dev`, merged back to `dev`. e.g. `feature/F2-pdf-parser` |
| `fix/<short-name>` | Bug fixes | Same rules as feature |
| `chore/<short-name>`, `docs/<short-name>` | Tooling, docs | Same rules |

A feature (e.g. F2) is split into **several small branches/PRs**, for example: `F2-source-model`, `F2-upload-api`, `F2-sources-page`, `F2-crawler`, `F2-pdf-parser`.

### 4.2 Daily git routine

```bash
git switch dev && git pull                     # start of day
git switch -c feature/F2-pdf-parser            # new piece of work
# ... work, commit small and often ...
git fetch origin && git rebase origin/dev      # at least once a day, and before opening a PR
git push -u origin feature/F2-pdf-parser       # then open a PR into dev
```

- Rebase your **own** feature branch on `dev`; never rebase `dev` or `main`.
- After a PR is merged, delete the branch and start the next one from fresh `dev`.

### 4.3 Commit messages (Conventional Commits)

```
feat(ingestion): parse Bangla PDFs with PyMuPDF
fix(auth): reject expired session cookie
test(answer-engine): add tenant isolation test
chore(docker): add healthcheck for minio
docs(architecture): update latency budget
```

### 4.4 Pull requests

**Open a PR when:** the piece works, has tests, CI passes locally, and it's rebased on `dev`. Open a **Draft PR** early if you want feedback.

**PR template** (`.github/pull_request_template.md`):

```markdown
## What
<one-paragraph summary>  Closes #<issue>

## Feature
F<id> – <name>

## How to test
1. `docker compose up`
2. ...

## Checklist
- [ ] Tests added/updated and passing
- [ ] Migration included (if DB changed) and only one new Alembic head
- [ ] API schema changed? → frontend client regenerated
- [ ] Every new table has workspace_id + RLS policy
- [ ] Screenshots for UI changes
- [ ] No secrets, .env, or large files committed
```

**Review rules:**
- Reviewer rotation: **A's PRs → B, B's PRs → C, C's PRs → A**, switched every week so everyone reviews everyone.
- Review within **24 hours** (same day if it blocks someone).
- Reviewer checks: it runs, tests make sense, tenant isolation, naming, no obvious latency mistakes.
- Comments are about code, not the person. The author resolves comments; the reviewer approves.

**Merge:** **Squash and merge** into `dev` (one clean commit per PR). `dev` → `main` uses a normal **merge commit** at each weekly release.

### 4.5 GitHub repository settings
- Branch protection on `main` and `dev`: require PR, 1 approval, passing CI, up-to-date branch, no force-push, no deletion.
- `CODEOWNERS` so the right person is auto-requested for shared areas:
  ```
  /docker-compose*.yml                    @member-A
  /deploy/                                @member-A
  /backend/alembic/                       @member-A
  /backend/app/core/                      @member-B
  /backend/app/modules/answer_engine/     @member-B
  /backend/app/providers/                 @member-C
  /backend/app/verticals/                 @member-C
  /frontend/src/components/ui/            @member-C
  /widget/                                @member-B
  ```
- Labels: `F1`…`F12`, `frontend`, `backend`, `worker`, `bug`, `blocked`, `needs-contract`.
- GitHub Projects board: **Backlog → This week → In progress → In review → Done**.

### 4.6 Issues
- One issue per PR-sized task, labelled with its feature, assigned to one person.
- Template: *Goal · Acceptance criteria · API/contract link · Depends on*.
- If blocked, add the `blocked` label and say so in the daily sync **the same day**.

---

## 5. Docker Setup (shared by everyone)

### 5.1 Files

```
docker-compose.yml           # all services (base)
docker-compose.override.yml  # dev: hot reload, mounted source, exposed ports (auto-loaded)
.env.example                 # every variable documented; copy to .env
Makefile                     # short commands for the whole team
```

### 5.2 Compose profiles (so laptops aren't overloaded)

| Profile | Services | When to use |
|---|---|---|
| *(default)* | frontend, api, worker, db, redis, minio | Most daily work |
| `ai` | + ollama | Local LLM / embeddings, test runs |
| `voice` | + livekit, voice-agent | F9 voice work |

Tracing goes to **Langfuse Cloud** (free tier, a separate dev project), so no tracing container runs locally.

```bash
docker compose up                                     # core
docker compose --profile ai --profile voice up        # core + local models + voice
```

### 5.3 Makefile commands

| Command | Does |
|---|---|
| `make up` / `make down` | Start / stop core services |
| `make migrate` | Run Alembic migrations |
| `make seed` | Load demo workspaces (shop, bank, Islamic site) and fixtures |
| `make test` | Backend + frontend tests in containers |
| `make lint` | ruff + mypy (backend), eslint + tsc (frontend) |
| `make api-client` | Regenerate the frontend TypeScript client from FastAPI's OpenAPI |
| `make reset-db` | Drop, migrate, and seed (when your DB gets messy) |

### 5.4 Rules
- Every service has a **healthcheck**; `api` waits for `db` and `redis` to be healthy.
- Source code is mounted in dev, so backend (`uvicorn --reload`) and frontend (`next dev`) reload on save.
- Pin image versions (no `latest`).
- `.env` is in `.gitignore`. New variable → add it to `.env.example` in the same PR.
- Ollama models are downloaded once into a named volume, not into the repo.

---

## 6. Keeping Separate Work in Sync

This is the most important section. These seven mechanisms keep three parallel tracks from breaking each other.

### 6.1 API contracts (frontend ↔ backend)
- The **backend Pydantic schemas are the single source of truth.** FastAPI generates OpenAPI from them.
- The frontend never hand-writes API types: `make api-client` generates a typed client (openapi-typescript) into `frontend/src/api/`.
- **Contract PR first:** when a feature needs a new endpoint, the first PR contains only the route signature, request/response schemas, and a stub returning example data. Once merged, the frontend and the real backend logic proceed in parallel.
- CI fails if the committed client is out of date with the backend schema.

### 6.2 Python interfaces (backend ↔ backend)
Shared modules have a fixed interface from **Day 2**, with a stub implementation:

| Interface | Owner | Used by | Stub |
|---|---|---|---|
| `answer_engine.answer(workspace_id, messages, channel) -> AsyncIterator[Chunk]` | B | F6, F8, F9 | Returns a canned answer with a fake source |
| `providers.LLM / Embedder / Reranker / STT / TTS` | C | Everyone | Fake provider returning fixed outputs (also used in unit tests) |
| `ingestion.ingest_source(source_id)` | A | F12 | No-op that marks the source "done" |
| `verification.run_tests(agent_version_id) -> test_run_id` | C | F12 | Creates a run with fixed results |

Changing a shared interface needs a PR reviewed by **all three** members.

### 6.3 Seed data and fixtures
`make seed` creates three demo workspaces (shop, bank, Islamic site) with sources, chunks, approved facts, an agent version, and sample conversations. That's why B can build the Answer Engine before A's extraction is finished, and C can build grading before simulation is finished. The owner of each table keeps its seed data up to date.

### 6.4 Database migrations
- Only Alembic changes the schema; never edit the DB by hand.
- **One migration per PR**, named clearly (`add_vocabulary_term`).
- Before opening the PR: rebase on `dev`, then `alembic heads` must show **one** head. If someone merged a migration first, re-point yours (`down_revision`) to theirs.
- CI checks for a single head and runs migrations up and down on a fresh DB.
- Every new business table includes `workspace_id` and an RLS policy in the same migration (Member A reviews all migrations).

### 6.5 Feature flags
Unfinished features merge to `dev` behind a flag (`FEATURE_VOICE=false`) rather than waiting on a long branch. `dev` always runs.

### 6.6 Communication rhythm

| When | What | Length |
|---|---|---|
| Every day | **Stand-up** (call or group chat): done yesterday / doing today / blocked? | 10–15 min |
| Mon, Wed, Fri | **Integration check**: pull `dev`, `make reset-db`, run the full flow together, log bugs as issues | 30 min |
| End of each week | **Demo + release**: show the week's features, open the `dev → main` PR, tag a version | 45 min |
| Start of each week | **Planning**: move issues to "This week", agree on contracts needed | 30 min |

### 6.7 Definition of Done (per feature)
- [ ] Backend API, worker jobs, and frontend page all merged to `dev`
- [ ] Unit tests + at least one API test; isolation test if it touches business data
- [ ] Seed data updated
- [ ] Works after `make reset-db` on a teammate's machine
- [ ] Design doc `docs/04-design/F<id>-<name>.md` updated to match what was built (endpoints, data, flows, how to test)
- [ ] Shown at the weekly demo

---

## 7. CI (GitHub Actions)

On every PR to `dev` and `main`:

1. **Backend:** ruff, mypy, pytest (with a PostgreSQL + pgvector service container).
2. **Migrations:** single-head check; upgrade + downgrade on a fresh DB.
3. **RLS isolation tests:** workspace X cannot read workspace Y's rows.
4. **Frontend:** eslint, `tsc --noEmit`, unit tests, `next build`.
5. **API client check:** regenerate and fail on diff.
6. **Docker build** of each image (cached). On `main`, images are built **multi-arch (amd64 + arm64)** and pushed to GitHub Container Registry, because the Oracle server is ARM64 (see [architecture.md](../02-architecture/architecture.md) §11).
7. *(Week 3)* **Smoke test:** Compose up, seed, run a 5-scenario text test run against the stub/fake providers.

---

## 8. Three-Week Schedule

### Week 0 / Days 1–2: Foundation (everyone together)

| Member | Foundation task |
|---|---|
| **A** | GitHub repo, branch protection, labels, board, templates, CODEOWNERS; `docker-compose.yml` + override + profiles + healthchecks; Makefile; CI workflow; Alembic setup |
| **B** | FastAPI skeleton (`core/` config, DB session with `SET LOCAL app.workspace_id`), base models (`workspace`, `membership`), RLS policy pattern + isolation test, **dev login stub**; `answer_engine` interface + stub |
| **C** | Next.js shell (layout, navigation, workspace switcher, UI kit), `make api-client` pipeline; `providers/` interfaces + fake providers + Ollama provider; seed script skeleton |

**Done when:** all three run `make up && make seed`, open the dashboard, "log in" with the dev stub, and see a demo workspace; CI is green on `dev`.

### Week 1: Core slices start (Days 3–7)

| Member | Work | Contract PRs needed first |
|---|---|---|
| **A** | F2: source model, upload to MinIO, sources page, crawler (httpx → trafilatura → Playwright), PDF/DOCX parsing (Bangla check), chunker, vocabulary page | Sources API |
| **B** | F1: Google OAuth, session cookie, roles, members page, workspace creation with vertical. F4 start: embeddings job, hybrid search (pgvector + pg_trgm, RRF) on seed chunks | Auth API, Workspace API |
| **C** | F11: Bangla benchmark (STT, LLM, TTS, embeddings) → results in `docs/09-quality/benchmark.md`. F5: agent version model, config schema, vertical packs, agent settings page | Agent API |

**Integration milestone (Fri):** real Google sign-in → create a shop workspace → upload a PDF → see chunks; benchmark results chosen; agent settings saved.
**Release:** `v0.1`

### Week 2: The verified agent (Days 8–14)

| Member | Work |
|---|---|
| **A** | F3: fact extraction jobs, missing/conflict flags, fact review page, reviewer approval; keep seed facts updated |
| **B** | F4 finish: answer cache, fact lookup, reranker (time-limited), generation with sources, "I don't know" path, test chat page; Langfuse tracing |
| **C** | F6: scenario generator (Bangla / English / Banglish, vertical templates, isolation probes), simulated caller, tests page with progress. F7 start: grader + scoring |

**Integration milestone (Fri):** shop sources → approved facts → agent → test chat answers in Bangla with sources → test run produces results.
**Release:** `v0.2`

### Week 3: Channels, operations, demo (Days 15–21)

| Member | Work |
|---|---|
| **A** | F10: conversation storage, handoff tickets + email, unanswered questions, dashboard stats. F12: re-crawl, page/fact diff, change review page, trigger retest |
| **B** | F8: widget config, allowed domains, WebSocket chat, `agent.js`, embed code page. F9: LiveKit agent worker, voice token, voice mode in widget, latency check |
| **C** | F7 finish: Readiness Score, critical + reviewer gates, failure details page, downloadable report. Polish UI, demo data for bank and Islamic site |
| **All** | Days 19–21: deployment to the Oracle VM + Vercel (HTTPS, domain, firewall, backups), end-to-end testing, bug fixes, documentation, demo rehearsal |

**Do earlier (Week 1, Member A):** create the Oracle account (home region Singapore or Mumbai), provision the ARM VM, and deploy a "hello world" API there. Free capacity can take days to obtain, so this must not wait until Week 3.

**Final milestone:** the full demo from [feature-plan.md](feature-plan.md): shop agent answers in Bangla on a demo site → unknown question → handoff → change a price → retest catches it → bank and Islamic agents refuse restricted questions → Readiness reports.
**Release:** `v1.0`

### Workload balance check
Each member owns about 4 features, with frontend and backend work in every week. Voice (B) and verification (C) are the riskiest, so A's Week 3 features (F10, F12) are the first to be simplified if time runs short.

---

## 9. Handling Problems

| Situation | What to do |
|---|---|
| You're blocked by someone's unfinished work | Use the stub/seed; if the stub is missing, open a `needs-contract` issue and raise it at stand-up |
| Merge conflict | Rebase on `dev`, resolve locally, rerun tests; if it touches someone else's code, pair with them for 10 minutes |
| Two migrations conflict | The second one to merge re-points `down_revision`; never merge with two heads |
| `dev` is broken | Fixing it is top priority for whoever merged last; revert the PR if it takes longer than an hour |
| A feature is behind schedule | Raise it at Wednesday's integration check; cut scope (to "later") rather than skipping tests |
| Disagreement on design | Write 3–5 lines in the issue with the options; decide at stand-up; record it as an ADR in `docs/03-decisions/adr/` |

---

## 10. Documentation in the Repo

All documentation lives in `docs/`. The map and the rules for writing docs are in [docs/README.md](../README.md) and [docs/CONVENTIONS.md](../CONVENTIONS.md).

---

## 11. To Decide as a Team

- [x] Members: **A** = Md Hasan Jamil (`@jamil`), **B** = Md Samidul Islam (`@cmidul`), **C** = Muhammad Rahatul Islam (`@islamrahat`). Decided 2026-12-03.
- [ ] GitHub organization or personal account for the repo, and repo name.
- [ ] Stand-up time and channel (call vs. group chat).
- [ ] Start date of Day 1.
