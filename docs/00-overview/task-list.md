# Task List

**Version:** 1.4 · **Date:** 2026-12-22 · **Owner:** Md Hasan Jamil (A) · **Status:** Draft

This is the full list of tasks, in order, and the only detailed schedule. You don't need to read it all. Open the week you are in and work from top to bottom. To learn how to give out tasks, read the [team lead guide](team-lead-guide.md).

## 1. How to read the tables

| Column | Meaning |
|---|---|
| **Task** | A short ID and what to build. `F8-2` means feature 8, task 2 |
| **Owner** | A = Jamil, B = Samidul, C = Rahatul |
| **Level** | How much the agent checks your understanding: **Deep** = a lot, **Standard** = some, **Light** = a little |
| **Requirements** | Rules from the [SRS](../01-requirements/srs.md). The agent reads these for you |
| **Do these first** | Tasks that must be merged before this one (sometimes a fake version, called a stub, is enough) |
| **What you learn** | What you should be able to explain at the end |

**To start a feature,** type `/feature F8`. The agent first makes the plan and the simple version, then builds the tasks one by one.

**To do one task,** type `/feature F8-2`.

## 2. Days 1–3: Foundation

Goal: the project runs on all three laptops, and a fake chat reply appears on the screen.

| Task | Owner | Level | Requirements | Do these first | What you learn |
|---|---|---|---|---|---|
| **F0-1** Create `dev`, protect branches, merge the Git setup as the first PR | A | Deep | NFR-M-04 | — | Branches, protection, review |
| **F0-2** Docker Compose, healthchecks, Makefile; check file-storage signed URLs | A | Standard | NFR-PO-01, NFR-R-04 | F0-1 | Containers, startup order |
| **F0-3** Alembic setup and backend CI | A | Standard | NFR-M-02, NFR-M-03 | F0-2 | Migrations, CI |
| **F0-4** FastAPI skeleton: config, errors, logging | B | Light | NFR-M-01, NFR-S-03, NFR-PO-02 | F0-2 | How a request moves through the app |
| **F0-5** Tenant session, base models, RLS pattern, isolation test | B | Deep | NFR-S-01 | F0-3, F0-4 | Row-level security, transactions |
| **F0-6** Next.js shell with Bangla and English | C | Standard | UI-02, UI-03, NFR-L-03 | F0-2 | Server and client components |
| **F0-7** Provider interfaces and fake providers | C | Standard | — | F0-4 | Interfaces, testing without real models |
| **F0-8** Seed script and generated API client | C | Light | CI-02 | F0-5, F0-6 | Contract-first development |
| **F0-9** Answer Engine interface with stub; dev login | B | Standard | FR-1.08 | F0-5, F0-7 | Async streams |
| **F0-10** Thin slice: page → WebSocket → stub → streamed reply | All | Deep | — | F0-8, F0-9 | How the whole system connects |

- Do these tasks one at a time, for example `/feature F0-5`. They have no separate simple version.
- Build **F0-10** together on one screen. Take turns directing the agent.

**Finished when:** `make up && make seed` works on every laptop, everyone can open a demo workspace, and a fake reply appears. The automatic checks (CI) pass.

## 3. Days 4–7: Week 1

Goal: a shop owner can sign in and upload a document.

| Task | Owner | Level | Requirements | Do these first | What you learn |
|---|---|---|---|---|---|
| **F2-1** Sources design and contract | A | Standard | — | F0-10 | API design |
| **F2-2** Source model, CRUD, statuses, deletion | A | Deep | FR-2.01, FR-2.08, FR-2.11 | F2-1 | Migration + RLS from scratch |
| **F2-3** Upload to file storage (S3); parse files with Bangla checks | A | Standard | FR-2.04, FR-2.05, NFR-S-07, NFR-R-02, NFR-PO-03, NFR-L-02 | F2-2 | Background jobs, Unicode |
| **F2-4** Crawler with SSRF guard, limits, page hashes, browser fallback | A | Standard | FR-2.02, FR-2.03, FR-2.09, NFR-P-06, NFR-S-04 | F2-2 | Concurrency, untrusted input |
| **F2-5** Structure-aware chunker | A | Deep | FR-2.10 | F2-3 | Why chunking changes answer quality |
| **F2-6** Sources page, vocabulary, manual facts | A | Light | FR-2.06, FR-2.07, UI-05 | F2-2 | How a page loads and updates data |
| **F1-1** Auth design and contract | B | Standard | — | F0-10 | Threat thinking |
| **F1-2** Google sign-in and session cookie | B | Standard | FR-1.01, FR-1.02, NFR-S-02, NFR-S-05 | F1-1 | OAuth, cookies, CSRF |
| **F1-3** Workspaces, roles, invites | B | Standard | FR-1.03, FR-1.04, FR-1.05, FR-1.06, FR-1.07 | F1-2 | Authorization |
| **F1-4** Sign-in, workspace and members pages | B | Light | — | F1-3 | Forms, generated client |
| **F4-1** Answer Engine design; embedding job on seed chunks | B | Standard | — | F0-10 | Embeddings |
| **F4-2** Hybrid search in one SQL query | B | Deep | FR-4.04, NFR-P-03 | F4-1 | Indexes, `EXPLAIN ANALYZE` |
| **F11-1** Write the Bangla, English and mixed test set | C | Deep | FR-11.01 | F0-7 | What good evaluation data looks like |
| **F11-2** Benchmark runner | C | Light | FR-11.02 | F11-1 | Measuring models fairly |
| **F11-3** Publish results; team picks providers | C | Deep | FR-11.03, NFR-L-04 | F11-2 | Deciding from data |
| **F5-1** Agent design and contract | A | Standard | — | F0-10 | Schema design |
| **F5-2** Immutable agent versions, validation, and the shared audit log | A | Deep | FR-5.04, FR-5.05, NFR-S-06 | F5-1 | Versioned data |
| **F5-3** Vertical packs: e-commerce, then bank and Islamic | C | Standard | FR-5.01, FR-5.06, VR-E-01, VR-E-03, VR-E-04, VR-B-01, VR-B-02, VR-B-03, VR-I-01, VR-I-02 | F5-2 | Rules as configuration |
| **F5-4** Agent settings page | C | Light | FR-5.02, FR-5.03 | F5-2 | Forms and validation |

**This week is crowded. Finish these first:**

- Jamil: F2-2, F2-3, F2-5, then F5-1
- Samidul: F1-2, F1-3, F4-2
- Rahatul: F11-1 → F11-3 (see the notes below)

The rest can move to Week 2.

**Change on 2026-12-18:** Rahatul cannot work this week. His Week 1 tasks moved: F11-1, F11-2, F11-3 to Samidul (they unblock his F4-3 through F11-4), and F5-1, F5-2 to Jamil (F5-1 this week, F5-2 early Week 2). F5-3 and F5-4 stay with Rahatul for when he is back. The team still picks the providers together in F11-3.

**Change on 2026-12-22:** Rahatul is back. F11-1, F11-2 and F11-3 return to him, starting with F11-1. He does F5-3 and F5-4 after F5-2 is merged. F5-1 and F5-2 stay with Jamil.

**Finished when:** you can sign in with Google, create a shop, upload a PDF, and see its text split into pieces. The AI providers are chosen. Release `v0.1`.

## 4. Days 8–14: Week 2

Goal: the agent answers in Bangla, and the system tests it.

| Task | Owner | Level | Requirements | Do these first | What you learn |
|---|---|---|---|---|---|
| **F11-4** Connect the chosen providers, with timeouts and a backup model | C | Standard | NFR-R-01 | F0-7, F11-3 | Handling outside services that fail |
| **F3-1** Facts, text approval and knowledge release design and contract | A | Standard | — | F2-5 | Data modelling |
| **F3-2** Extraction jobs with source links | A | Standard | FR-3.01, FR-3.02 | F3-1 | Structured model output |
| **F3-3** Missing and conflicting facts | A | Deep | FR-3.03, FR-3.04 | F3-2 | Turning fuzzy output into firm rules |
| **F3-4** Approve, edit, reject facts and source text, with history | A | Standard | FR-3.05, FR-3.06, FR-3.07, FR-3.08, NFR-S-06 | F3-1 | State changes, audit trails |
| **F3-5** Fact and text review page | A | Light | — | F3-4 | How a page loads and updates data |
| **F3-6** Knowledge releases: fix approved content to an agent version | A | Deep | FR-5.07 | F3-4, F5-2 | Versioned data, safe publishing |
| **F4-3** Grounded, streamed answers and the "not sure" path | B | Deep | FR-4.01, FR-4.06, FR-4.07, FR-4.09, FR-4.12, FR-4.13, NFR-L-01 | F4-2, F11-4 (fake model to start) | RAG, streaming, prompt injection |
| **F4-4** Langfuse spans and the first latency baseline | B | Standard | NFR-P-02, NFR-P-03 | F4-3 | p50, p95, finding the bottleneck |
| **F4-5** Cache and fact lookup, run in parallel with search | B | Deep | FR-4.02, FR-4.03, FR-4.11, VR-E-02 | F4-4, F3-4 (seed facts to start) | `asyncio`, cache invalidation |
| **F4-6** Reranker with time limit | B | Standard | FR-4.05 | F4-4 | Quality against speed |
| **F4-7** Test chat page with sources | B | Light | FR-4.10 | F4-3 | Rendering a stream |
| **F6-1** Verification design and contract | C | Standard | — | F5-2 | Designing a test system |
| **F6-2** Scenario generator and custom scenarios | C | Standard | FR-6.01, FR-6.02, FR-6.03, FR-6.04, FR-6.08 | F6-1 | Adversarial testing |
| **F6-3** Simulated caller and test-run jobs | C | Deep | FR-6.05, FR-6.06, FR-6.07 | F6-2 | Multi-turn loops, job progress |
| **F6-4** Scenarios and test-run page | C | Light | UI-05 | F6-3 | Showing live progress |
| **F7-1** Grading design; fixed checks with evidence | C | Deep | FR-7.03 | F6-3 | What can be checked without a model |
| **F7-2** Model grader, compared with human verdicts | C | Standard | FR-7.01, FR-7.02 | F7-1, F11-4 | When to trust an AI judge |

**This week is crowded for Jamil.** Finish F3-2, F3-4 and F3-6 first; F3-5 can start as a very simple page.

**Until F10-1 is ready,** the Answer Engine only reports that it could not answer. F10-1 saves those questions.

**Vertical rules:** F5-3 builds the bank, shop and Islamic rules. F6-2 must create test scenarios for every `VR-…` requirement.

Do F4-4 (measuring speed) before F4-5 and F4-6 (making it faster). Without a "before" number, you can't show an improvement.

**Finished when:** a shop's approved facts give a correct Bangla answer with its source, and a test run shows results. Release `v0.2`.

## 5. Days 15–21: Week 3

Goal: customers can use it, and the demo works.

| Task | Owner | Level | Requirements | Do these first | What you learn |
|---|---|---|---|---|---|
| **F7-3** Readiness Score and gates, including reviewer approval | C | Deep | FR-7.05, FR-7.06, VR-B-04, VR-I-03 | F7-2 | Scores against hard rules |
| **F10-1** Conversations design, contract and storage, including unanswered questions | A | Standard | FR-10.01, FR-4.08 | F4-3 | Writing data without slowing replies |
| **F10-2** Handoff triggers, tickets, email | A | Deep | FR-10.02, FR-10.03, FR-10.04, FR-10.05 | F10-1 | State machines |
| **F10-3** Unanswered questions and dashboard stats | A | Light | FR-10.06, FR-10.07 | F10-1 | Aggregate queries |
| **F12-1** Change detection design; re-crawl, diff, approve changes | A | Deep | FR-12.01, FR-12.03, FR-12.04 | F2-4, F3-6 | Diffing, idempotent jobs |
| **F12-2** New version and retest after an approved change; old version stays live | A | Standard | FR-12.05, FR-12.06 | F12-1, F6-3 | Events between modules |
| **F8-1** Widget design, config, embed code, allowed domains, rate limits | B | Standard | FR-8.01, FR-8.02, FR-8.03, FR-8.05, FR-8.07 | F4-3, F7-3 (a seed version marked Ready is enough to start) | Public endpoint security |
| **F8-2** Production WebSocket chat with reconnect | B | Deep | FR-8.04, CI-03 | F8-1 | Connection lifecycle |
| **F8-3** Preact widget with CI size check | C | Deep | FR-8.06, UI-04, NFR-P-08 | F8-1, F8-2 (fake reply to start) | Bundles, Shadow DOM |
| **F9-1** Voice design, token and LiveKit worker | B | Standard | FR-9.02, FR-9.03, FR-9.04, FR-9.06, NFR-P-01, NFR-P-04, CI-04, VR-I-04 | F8-1, F11-4 | Real-time audio, latency budgets |
| **F9-2** Voice mode in widget and dashboard, loaded on demand | B | Standard | FR-9.01, FR-9.05, FR-9.07, NFR-P-09, HW-01 | F9-1, F8-3 | Code splitting |
| **F7-4** Failure details, overrides, run history | C | Light | FR-7.04, FR-7.07, FR-7.09, NFR-S-06 | F7-3 | Explaining results to users |
| **F7-5** Downloadable report | C | Light | FR-7.08, NFR-U-02 | F7-3 | Document generation |
| **REL-3** Demo data, bug fixes, memory check with the server's limits, two full rehearsals on a laptop | All | Deep | UI-01, NFR-U-01, NFR-A-01, NFR-A-02, NFR-A-03, NFR-P-05 | F7-5, F9-2, F10-3, F12-2 | Presenting and defending decisions |

- Stop adding features on Day 18. Use Days 19–21 for bugs, the memory check, and demo practice. If a feature was cut, REL-3 does not wait for it.
- Before rehearsing, put the demo websites online as free public pages. The crawler refuses `localhost` for safety. The steps are in [architecture.md](../02-architecture/architecture.md) §11.9.
- Rahatul does F7-3 first, because the widget only serves a version that is Ready. Then F8-3 (the widget), so Samidul has time for voice.
- Samidul and Rahatul agree on the chat message format in F8-1. Rahatul can then build the widget against a fake reply.

**Finished when:** the full demo in the [feature plan](feature-plan.md) §8 works twice in a row on a laptop. Release `v1.0`.

## 6. After `v1.0`: Put it online

Goal: the same system runs on a Contabo VPS, and people can open it from anywhere. Nothing here blocks the first version. Start at least a week before any online demo.

| Task | Owner | Level | Requirements | Do these first | What you learn |
|---|---|---|---|---|---|
| **REL-1** Buy one month of the VPS; deploy to Contabo and Vercel with a domain, HTTPS and a firewall | A | Standard | CI-01, NFR-S-08, NFR-PO-01 | REL-3 | Servers, HTTPS, network latency |
| **REL-4** Nightly backups outside the server; test a restore | A | Standard | NFR-R-03 | REL-1 | Operations |
| **REL-2** Load test: 10 chats and 3 voice sessions, including a busy evening hour | B | Standard | NFR-P-07 | REL-1 | Behaviour under load |

- Before buying, do the checks in [ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md): one-month price, fees, cancellation, UDP, and payment card.
- If REL-2 fails because the server is slow, don't renew it. Move to another VPS with the same Docker Compose setup.

**Finished when:** the full demo works on the server, a backup was restored, and the load test passed. Release `v1.1`.

## 7. Teaching sessions

Each person teaches what they built for 15 minutes, without the agent. Then the other two try something small.

| When | Topic | Teacher | The other two try this |
|---|---|---|---|
| Day 2 | Git | A | Create a merge conflict, resolve it, then revert a PR |
| Day 3 | Tenant isolation | B | Remove an RLS policy locally and watch the test fail |
| Day 7 | Search and indexes | B | Read a query plan and find the slowest step |
| Day 7 | Bangla benchmark | C | Score ten answers by hand and compare |
| Day 12 | Latency | B | Find the slowest span in a trace |
| Day 14 | Grading | C | Find one verdict the grader got wrong |
| Day 18 | Bundle size | C | Import LiveKit eagerly and watch the size check fail |
| After `v1.0` | Deployment | A | Restore a backup from the runbook alone |

## 8. Running two agents at the same time

Do this only when you are comfortable with one agent. The second agent needs its own copy of the project folder, or the two will overwrite each other.

Make the copy:

```bash
git worktree add ../kothok-F2-6 -b feature/F2-sources-page origin/dev
```

Open the second agent in that new folder. Delete the folder after the work is merged:

```bash
git worktree remove ../kothok-F2-6
```

Never let two agents change the same files, or change the database at the same time.
