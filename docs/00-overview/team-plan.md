# Team Workflow Plan: 3 Members, Feature-Wise, Full-Stack

**Version:** 1.2 · **Date:** 2026-12-09 · **Owner:** Md Hasan Jamil (A) · **Status:** In review
**Based on:** [architecture.md](../02-architecture/architecture.md) (v1.3), [feature-plan.md](feature-plan.md), [blueprint.md](blueprint.md) v3.1 · **Rules:** [CONTRIBUTING.md](../../CONTRIBUTING.md) and [AGENTS.md](../../AGENTS.md) take precedence over this plan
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
| **A**: Md Hasan Jamil (`@j-ami-l`) | **Data pipeline** | F2 Sources & ingestion · F3 Facts & approval · F10 Conversations, handoff & dashboard · F12 Change detection & retest | Docker Compose, CI pipeline, database migrations rules |
| **B**: Md Samidul Islam (`@cmidul`) | **Conversation runtime** | F1 Auth, workspaces & RLS · F4 Answer Engine & test chat · F8 Chat widget (server side) · F9 Voice | Security review, Langfuse tracing setup |
| **C**: Muhammad Rahatul Islam (`@islamrahat`) | **Agent & verification** | F11 Bangla benchmark · F5 Agent builder & vertical packs · F6 Test generation & simulation · F7 Grading, Readiness Score & report · F8 widget bundle (task F8-3) | Frontend shell & design system, provider abstraction |

Every member also does: code reviews, writing tests for their features, and documentation for their features.

---

## 3. Feature List and Dependencies

| ID | Feature | Owner | Backend work | Frontend work | Depends on | Unblocked early by |
|---|---|---|---|---|---|---|
| F0 | Foundation | **All** | Repo, Compose, DB base, CI, provider interfaces | Next.js shell, layout, API client | — | — |
| F1 | Auth (Google OAuth), workspaces, roles, RLS | B | OAuth, DB-backed session, membership, RLS policies, `SET LOCAL` middleware | Sign-in, workspace create (vertical, languages), members page | F0 | Dev login stub (Day 2) |
| F2 | Sources & ingestion + vocabulary | A | Source CRUD, S3 upload, crawler (httpx → Playwright), parsers, chunker, `ingest` jobs | Sources page, upload, status list, vocabulary page | F0, F1 | Dev login stub |
| F3 | Facts & approval | A | Extraction jobs, missing/conflict detection, approve/edit API for facts and source text, knowledge releases | Fact and text review page, reviewer view | F2 | **Seed chunks** fixture |
| F4 | Answer Engine & test chat | B | Cache, fact lookup, hybrid search, rerank, generation, `embed` jobs, chat API | Dashboard test chat with sources | F0, F3 | **Seed facts + chunks** fixture |
| F5 | Agent builder & vertical packs | C | Agent versions, config schema, 3 vertical packs | Agent settings page (name, tone, voice, languages, greeting) | F1 | Seed workspace |
| F6 | Test generation & simulation | C | Scenario generator, simulated caller, `tests` jobs | Scenario list, run tests button, progress | F4, F5 | **Answer Engine stub** |
| F7 | Grading, Readiness Score & report | C | Grader, scoring, gates, report file, `grade` jobs | Readiness page, failure details, report download | F6 | Fake test results fixture |
| F8 | Chat widget | B (bundle: C) | Widget config, allowed domains, WebSocket chat | `agent.js` bundle, embed code page, widget settings | F4, F7 | Answer Engine stub; seed agent version marked Ready |
| F9 | Voice | B | LiveKit agent worker, token endpoint, STT/TTS providers | Voice mode in widget | F4, F8, F11 | Hosted STT/TTS default |
| F10 | Conversations, handoff & dashboard | A | Conversation storage, handoff tickets, email notify, unanswered questions, stats API | Conversations page, handoff list, analytics cards | F4, F8 | Seed conversations fixture |
| F11 | Bangla benchmark | C | Benchmark scripts, test set, results | Results table in `docs/` | F0 | — |
| F12 | Change detection & retest (basic) | A | Re-crawl, page hash diff, fact diff, trigger test run | Change review page | F2, F3, F6 | — |

### Dependency picture

*Figure 1: Which feature needs which.*

```mermaid
flowchart LR
    F0 --> F1 --> F2 --> F3 --> F4
    F1 --> F5 --> F6
    F4 --> F6 --> F7
    F4 --> F8 --> F9
    F7 -- Ready status --> F8
    F8 --> F10
    F0 --> F11[F11 benchmark] -- provider choice --> F4
    F11 --> F9
    F2 & F3 & F6 --> F12
```

Stubs and fixtures break the chain so all three can work from Day 3 (Section 6).

---

## 4. Version Control (Git + GitHub)

### 4.1 Branches

| Branch | Purpose | Rules |
|---|---|---|
| `main` | Always demo-ready; only tested releases | Protected. Only receives release PRs from `dev` and urgent `hotfix/` PRs. Tagged `v0.1`, `v0.2`, … |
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
feat(sources): parse Bangla PDFs with PyMuPDF
fix(auth): reject expired session cookie
test(answer-engine): add tenant isolation test
build(docker): add healthcheck for seaweedfs
docs: update latency budget
```

### 4.4 Pull requests

**Open a PR when:** the piece works, has tests, CI passes locally, and it's rebased on `dev`. Open a **Draft PR** early if you want feedback.

The PR template is [.github/pull_request_template.md](../../.github/pull_request_template.md).

**Review rules:**
- Reviewer rotation: **A's PRs → B, B's PRs → C, C's PRs → A**, switched every week so everyone reviews everyone.
- Review within **24 hours** (same day if it blocks someone).
- Reviewer checks: it runs, tests make sense, tenant isolation, naming, no obvious latency mistakes.
- Comments are about code, not the person. The author resolves comments; the reviewer approves.

**Merge:** **Squash and merge** into `dev` (one clean commit per PR). `dev` → `main` uses a normal **merge commit** at each weekly release.

### 4.5 GitHub repository settings
- Branch protection on `main` and `dev`: require PR, 1 approval, passing CI, up-to-date branch, no force-push, no deletion. `main` needs 2 approvals, so all three members agree to a release. GitHub's free plan does not protect branches in a private repository: make the repository public or use GitHub Pro (free for students).
- [CODEOWNERS](../../.github/CODEOWNERS) requests the right reviewer for each area.
- Labels: the feature and area labels in [CONTRIBUTING.md §5](../../CONTRIBUTING.md), plus `bug`, `blocked`, `needs-contract`.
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
| *(default)* | frontend, api, worker, scheduler, db, redis, seaweedfs | Most daily work |
| `ai` | + ollama | Local LLM and simulated callers (embeddings run inside our own processes) |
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
| `answer_engine.answer(workspace_id, agent_version_id, messages, channel) -> AsyncIterator[Chunk]` | B | F6, F8, F9 | Returns a canned answer with a fake source |
| `providers.LLM / Embedder / Reranker / STT / TTS` | C | Everyone | Fake provider returning fixed outputs (also used in unit tests) |
| `sources.ingest_source(workspace_id, source_id)` | A | F12 | No-op that marks the source "done" |
| `verification.run_tests(workspace_id, agent_version_id) -> test_run_id` | C | F12 | Creates a run with fixed results |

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
4. **Frontend:** eslint, `tsc --noEmit`, unit tests, `next build`. Report the dashboard's bundle size; there is no limit until a baseline is measured.
5. **Widget:** eslint, `tsc --noEmit`, unit tests, production build. Fail if the JavaScript loaded before voice exceeds 50 KB gzipped (NFR-P-08).
6. **API client check:** regenerate and fail on diff.
7. **Docker build** of each image (cached). On `main`, images are also pushed to GitHub Container Registry, ready for the server (see [architecture.md](../02-architecture/architecture.md) §11).
8. *(Week 3)* **Smoke test:** Compose up, seed, run a 5-scenario text test run against the stub/fake providers.
9. **PR title and docs:** the title follows the commit rules, and relative links in the docs work.

---

## 8. Three-Week Schedule

The [task list](task-list.md) is the only detailed schedule. This table is a summary.

| When | A | B | C | Finished when | Release |
|---|---|---|---|---|---|
| **Days 1–3** Foundation | Repo, Docker, CI, Alembic | FastAPI skeleton, tenant session, RLS, dev login, Answer Engine stub | Next.js shell, API client, providers and fakes, seed data | A fake chat reply appears on all three laptops | — |
| **Days 4–7** Week 1 | F2 | F1, start F4 | F11, F5 | Sign in, create a shop, upload a PDF, see its chunks; providers chosen | `v0.1` |
| **Days 8–14** Week 2 | F3 | Finish F4 | Connect providers, F6, start F7 | Approved facts give a correct Bangla answer with its source; a test run shows results | `v0.2` |
| **Days 15–21** Week 3 | F10, F12 | F8 server side, F9 | Finish F7, F8 widget bundle | The full demo works twice in a row on a laptop | `v1.0` |
| **After `v1.0`** Put it online | Contabo VPS, Vercel, backups | Load test | Help fix what the load test finds | The full demo works on the server | `v1.1` |

New features stop on Day 18. Days 19–21 are for bugs, the memory check, documentation, and rehearsal.

**Deployment waits for `v1.0`.** We build and show the first version on laptops, then rent a Contabo VPS ([ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md)). To keep that step easy, put every address and secret in environment variables, and test voice between two devices as soon as F9 works (how: [architecture.md](../02-architecture/architecture.md) §11.9).

**Final milestone:** the full demo from [feature-plan.md §8](feature-plan.md).

### Workload balance check
Each member owns about 4 features, with frontend and backend work in every week. Voice (B) and verification (C) are the riskiest, so C builds the widget bundle (F8-3) in Week 3. If time runs short, cut in the order given in the [team lead guide](team-lead-guide.md) §8; that is the only cut list.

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

- [x] Members: **A** = Md Hasan Jamil (`@j-ami-l`), **B** = Md Samidul Islam (`@cmidul`), **C** = Muhammad Rahatul Islam (`@islamrahat`). Decided 2026-12-03.
- [x] Repository: `j-ami-l/Kothok` on GitHub, a personal account.
- [ ] Stand-up time and channel (call vs. group chat).
- [ ] Start date of Day 1.
