# System Architecture: Kothok

**Version:** 1.3 · **Date:** 2026-12-09 · **Owner:** Architecture steward · **Status:** In review
**Based on:** [blueprint.md](../00-overview/blueprint.md) (v3.1) and [feature-plan.md](../00-overview/feature-plan.md)
**Scope:** Course build (3 weeks) and the MVP that follows it. Items marked *(later)* are designed for but not built in the course.

**Changes in v1.3:** `v1.0` is built and shown on laptops; the server is a Contabo VPS (x86-64), set up after `v1.0` (Section 11, [ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md)).

**Changes in v1.2:** Ollama no longer runs on the server; SeaweedFS replaces MinIO; source text needs approval and knowledge is pinned to agent versions (ADR-0026); test runs use the live model; workspace lookup before the tenant is known; diagrams in Mermaid.

**Changes in v1.1:** frontend stack decided; full backend design (Section 6); latency reasoning; deployment design (Section 11); repository layout by domain module; Langfuse moved to its cloud free tier by default.

---

## 1. Goals and Constraints

| Goal | Target |
|---|---|
| Voice latency | First audio **≈ 1–1.5 s** after the customer stops speaking (p50); p95 under 2.5 s |
| Chat latency | First streamed token **< 1 s** (p50) |
| Correctness | Answers only from approved, workspace-scoped content; "I don't know" + handoff otherwise |
| Isolation | Zero cross-business data access, enforced in code **and** in the database |
| Language | Bangla, English, Banglish, both in conversations and in the dashboard UI |
| Cost | **$0/month** until `v1.0`: laptops, free tiers, local models. After that, one low-cost VPS and a domain name |
| Portability | Same Docker Compose on laptops and the server; managed services swappable by configuration |

**Constraints:** a 3-person team, 3 weeks, laptops with 16 GB RAM and a 4 GB AMD GPU (CPU inference), users in Bangladesh, no server until `v1.0`, then one x86-64 VPS (6 vCPU / 12 GB planned).

---

## 2. Decision Summary

| Area | Decision | Main reason | Rejected alternatives |
|---|---|---|---|
| Voice pipeline | **Cascaded:** streaming STT → LLM → streaming TTS | Best Bangla provider per layer; every answer can be grounded and verified | Speech-to-speech realtime models |
| Voice runtime | **LiveKit** server + LiveKit Agents (Python) | WebRTC, VAD, barge-in, self-hostable | Own audio stack |
| LLM hosting | **Hybrid:** hosted API (free tier first) for live conversations; **Ollama** on laptops for development, including simulated callers; test runs use the live LLM | Fast live answers; tests match production | Local-only, hosted-only |
| Grader | **Different hosted model** from the agent, rate-limited queue | Agent doesn't grade its own homework | Same model; local judge |
| Backend shape | **Modular monolith**, one Python package, **organised by domain module**, run as 4 process types | No network hops between parts; matches feature ownership | Microservices; layer-based folders |
| Backend framework | **FastAPI** (async), uvloop, orjson | Same language as AI code; OpenAPI | — |
| DB access | **SQLAlchemy 2.0 async + asyncpg** for CRUD; **hand-written SQL** for the retrieval hot path | Fast to build, full control where speed matters | SQLModel; raw SQL everywhere |
| Voice ↔ Answer Engine | **Imported in-process** by the voice agent | No network hop; identical code to what we verify | Calling the API over HTTP |
| Query embedding | **Local quantized multilingual model (ONNX, CPU)** in `api` and `voice-agent` | ~10–30 ms vs ~80–200 ms for a hosted call | Hosted embedding API on the hot path |
| Python tooling | **uv + ruff + mypy + pytest** | Fast builds, lockfile, one lint tool | Poetry, pip |
| Database | **PostgreSQL + pgvector + pg_trgm** | Data, vectors, Bangla-tolerant keyword search in one place | Qdrant |
| Knowledge versions | **Numbered knowledge releases pinned to agent versions**; facts and source text both need approval | Tested knowledge = live knowledge | One shared set of facts; a full copy per version |
| Tenant isolation | **Shared tables + `workspace_id` + Row-Level Security** | Simple; a code bug still can't leak data | Schema/database per tenant *(DB per tenant: possible Enterprise option later)* |
| Jobs | **arq** on Redis (+ arq cron as scheduler) | Async, small | Celery, RQ |
| Chat transport | **WebSocket** | Streaming; live staff takeover later | SSE |
| Crawler | **httpx + trafilatura first, Playwright fallback** (Crawl4AI) | ~10× faster for normal pages | Selenium |
| Retrieval | **Exact cache + semantic cache + fact lookup + hybrid search, run in parallel** → reranker → LLM | Fastest correct answer wins | Sequential pipeline; vector-only |
| Reranker | **Chat and voice**, skipped on a clear winner, hard ~120 ms timeout | Accuracy without breaking the voice budget | Chat only; never |
| File storage | **SeaweedFS** (S3 API) on the server; backups to S3-compatible storage outside the server | Co-located and free; S3 API keeps us portable | MinIO (archived); local disk |
| Tracing | **Langfuse Cloud (free tier)** by default; self-host on the server optional | Self-hosted Langfuse needs ClickHouse and more, too heavy for laptops | Prometheus only; logs only |
| Auth | **Google OAuth** (Authlib) in FastAPI → our own session (opaque token in an httpOnly cookie, hashed `session` row in PostgreSQL); our own roles | No passwords stored; roles stay ours | Clerk/Auth0, Auth.js |
| Frontend | **Next.js (one app)** + TypeScript, Tailwind + shadcn/ui, TanStack Query, react-hook-form + zod, next-intl (Bangla/English) | SEO public pages + dashboard in one codebase | Vite SPA; separate landing site |
| Widget | **Preact + Shadow DOM**, LiveKit client lazy-loaded | Tiny, can't break the host site's CSS | Vanilla TS; iframe |
| Deployment | **Vercel (frontend + widget CDN)** + **Contabo VPS** in Singapore (everything else), after `v1.0` | Low cost; all latency-critical parts on one machine near Bangladesh; no cold starts; UDP expected | Render free (sleeps, no free workers, no UDP); Vercel for backend (no WebSockets/workers) |

---

## 3. Where Latency Comes From (design reasoning)

One voice turn, approximate p50:

| Step | Time | Controlled by |
|---|---:|---|
| End-of-speech detection (VAD) | 300 ms | Tuning |
| STT final transcript | 250 ms | STT provider + network |
| **Our backend work** (cache, facts, search, prompt) | **20–60 ms** | **Our code + database** |
| LLM first token | 400 ms | LLM provider + network |
| TTS first audio | 200 ms | TTS provider + network |
| Network between all parts | 50–300 ms | **Where we deploy** |

Our own code is only about 3–5% of the turn. Optimization priority is therefore:

1. **Placement:** everything on the critical path on one machine, near Bangladesh.
2. **Overlap:** stream every stage; run independent steps in parallel; start on interim STT text.
3. **Avoid model calls:** cache and fact lookups skip the LLM (≈ 600 ms saved).
4. **One database round trip** per retrieval.
5. Python micro-optimizations last. Async Python is not the bottleneck, so a Go/Rust rewrite would save ~5 ms of ~1,200.

---

## 4. System Overview

*Figure 1: Where each part runs after deployment. Until `v1.0`, everything except the hosted AI services runs on a laptop.*

```mermaid
flowchart TB
    owner([Owner, staff, reviewer])
    customer([End customer on a business website])
    subgraph V[Vercel]
        web[Next.js public site and dashboard]
        cdn[agent.js widget]
    end
    subgraph O[Contabo VPS, Docker Compose]
        caddy[Caddy, HTTPS]
        api[api: REST, chat WebSocket, Answer Engine]
        voice[voice-agent: LiveKit Agents, Answer Engine]
        livekit[livekit-server]
        worker[worker: crawl, extract, embed, tests, grading]
        scheduler[scheduler: cleanup, backups]
        data[(PostgreSQL, Redis, SeaweedFS)]
    end
    ext[Hosted LLM, grader, STT, TTS, Langfuse Cloud]
    backup[(S3-compatible storage outside the VPS, backups)]

    owner --> web
    customer --> cdn
    web -- REST --> caddy
    cdn -- WebSocket chat --> caddy
    cdn -- WebRTC voice, UDP --> livekit
    caddy --> api
    livekit <--> voice
    api & voice & worker & scheduler --> data
    api & voice & worker --> ext
    scheduler --> backup
```

---

## 5. Frontend

### 5.1 Three surfaces

| Surface | Users | Priority | Rendering |
|---|---|---|---|
| Public site (landing, pricing, sign-in) | Prospective customers | SEO, first load | Server-rendered (Next.js) |
| Dashboard | Owner, staff, reviewer | Build speed, forms, tables, live progress | Client components calling FastAPI |
| Widget `agent.js` | End customers on business websites | Size, isolation, speed | Separate Preact bundle |

### 5.2 Stack
- **Next.js (App Router) + TypeScript**, **pnpm**.
- **Tailwind + shadcn/ui**; **TanStack Table** for large tables; **Recharts** for charts.
- **TanStack Query** for server data, caching, and polling job progress; Zustand only if global client state is needed.
- **Typed API client generated** from FastAPI's OpenAPI (`openapi-typescript` + `openapi-fetch`); never hand-written types.
- **react-hook-form + zod** for forms.
- **next-intl** with `[locale]` routes (`bn`, `en`); no hard-coded UI text. Bangla font (Noto Sans Bengali or Hind Siliguri) with adjusted line-height.
- **LiveKit React components** for test-talking to the agent in the dashboard.
- **Vitest** (unit) and **Playwright** (end-to-end).

### 5.3 Structure
```
frontend/src/app/
├── [locale]/(public)/      landing, pricing, sign-in        (SSR)
└── [locale]/(dashboard)/   sources, facts, agent, tests,    (client, behind login)
                            conversations, handoffs, settings
widget/                     Preact + Shadow DOM → agent.js (≤ 50 KB gzipped JS before voice, NFR-P-08)
```

The Next.js server does **not** handle auth or data; FastAPI owns both. The dashboard calls `api.<domain>` directly (no proxy through Vercel, which would add a hop to a distant region).

---

## 6. Backend Design

### 6.1 Modular monolith, four process types

All backend code is **one Python package** (`app`). It runs as four kinds of process, separated by **latency class** so batch work can never starve live conversations:

| Process | Latency class | Runs | Must never |
|---|---|---|---|
| `voice-agent` | Real-time | LiveKit loop + Answer Engine | Do CPU-heavy work, call the API over the network |
| `api` | Interactive | REST, chat WebSocket, Answer Engine for chat, LiveKit tokens | Parse documents, run test suites, block the event loop |
| `worker` | Batch | Crawl, parse, extract, embed documents, tests, grading | Serve users directly |
| `scheduler` | Background | arq cron: cleanup, backups (after `v1.0`), re-crawl *(later)* | — |

Each container has **CPU and memory limits** so a heavy test run cannot steal CPU from `voice-agent` on the shared VPS.

### 6.2 Code organisation: by domain module

```
backend/app/
├── core/            config (pydantic-settings), db (engine, tenant session), security,
│                    logging (structlog), errors, rate limiting, tracing
├── providers/       LLM, Embedder, Reranker, STT, TTS interfaces + implementations + fakes
├── modules/
│   ├── auth/            router · service · schemas
│   ├── workspaces/      router · service · models · schemas
│   ├── sources/         router · service · models · schemas · jobs   (crawler, parsers, chunker)
│   ├── facts/           router · service · models · schemas · jobs   (extraction, diff)
│   ├── agents/          router · service · models · schemas          (versions, vertical packs)
│   ├── answer_engine/   engine · cache · facts_lookup · retrieval.sql · rerank · prompts
│   ├── verification/    router · service · models · jobs             (scenarios, simulator, grader, scoring, reports)
│   ├── conversations/   router · service · models · ws               (chat WebSocket, transcripts)
│   ├── handoffs/        router · service · models
│   └── widgets/         router · service · models
├── verticals/       ecommerce/ · bank/ · islamic/   (schemas, rules, scenario templates, gates)
├── main.py          FastAPI app factory
├── worker.py        arq WorkerSettings (queues, cron)
└── voice.py         LiveKit Agents entrypoint (imports modules.answer_engine)
```

A module may import another module's **service**, never its models or SQL directly. Shared code lives only in `core/` and `providers/`.

### 6.3 Request path

*Figure 2: One dashboard request.*

```mermaid
flowchart TB
    A[HTTP request] --> B[Middleware: request id, session cookie, user]
    B --> C[Check workspace membership and role]
    C --> D[Open transaction, SET LOCAL app.workspace_id]
    D --> E[Router: validation and status codes]
    E --> F[Service: business rules]
    F --> G[(Database, RLS active)]
    F -->|long work| H[Enqueue arq job with workspace_id, return job id]
```

- Routers hold no business logic; services know nothing about HTTP.
- One error format: `{ "code": "...", "message": "...", "details": {...} }`, mapped in one exception handler.
- API versioned under `/api/v1`; OpenAPI is the contract for the frontend.
- Dependencies: `Depends(current_user)`, `Depends(require_role("reviewer"))`, `Depends(tenant_session)`.
- IDs: UUIDv7 (time-sortable); timestamps in UTC.

### 6.4 Answer Engine: parallel, not sequential

*Figure 3: The answer path. Every lookup uses the agent version's knowledge release.*

```mermaid
flowchart TB
    Q[Question: chat text or STT text] --> X[Exact cache in Redis, ~1 ms]
    Q --> M[Embed with local ONNX model, ~10-30 ms]
    Q --> K[Fact intent match, SQL on approved facts, ~5 ms]
    M --> SC[Semantic cache, pgvector, ~5 ms]
    M --> H[Hybrid retrieval, one SQL query, ~10-20 ms]
    X & SC & K --> W{First sufficient result wins}
    W -->|cache or fact hit| ANS[Answer with sources]
    H --> R[Rerank: skip if clear winner, ~120 ms limit]
    R --> G{Grounded in approved content?}
    G -->|yes| L[LLM stream with sources] --> ANS
    G -->|no| N[Not sure, offer handoff, record unanswered question]
```

- Implemented with `asyncio` tasks; cache hits short-circuit everything else.
- **Voice:** runs on interim STT text; if the final text differs meaningfully, it re-runs (cheap).
- **Language:** detected per turn; the LLM replies in the customer's language.
- **Prompt layout for provider caching:** fixed system prompt + vertical rules + workspace context first, retrieved chunks next, conversation last.
- **Voice answers:** 1–3 sentences (`max_tokens` capped); TTS starts at the first sentence boundary.

### 6.5 Database performance

- **Single round trip retrieval:** one SQL statement with CTEs for vector search, trigram search, and the RRF merge.
- **Filtered vector search:** a global HNSW index searches all tenants and filters afterwards, which can return too few results for a small tenant. So:
  - Tenants with fewer than ~20k chunks (typical shop or Islamic site): **exact cosine search** over their rows via a B-tree on `workspace_id`. Under ~10 ms and 100% recall.
  - Larger tenants (bank archives): HNSW with pgvector **iterative index scans**.
  - The threshold is chosen automatically per workspace from its chunk count.
- **Knowledge release filter:** every fact, chunk, and cache query also filters by review status and by the agent version's release (§9.2). It is part of the same single query.
- **RLS:** `SET LOCAL` per transaction; policies compare the indexed `workspace_id`; app role has no `BYPASSRLS`.
- **Pools:** asyncpg pool per process (small warm pool for `voice-agent`); statement timeouts on hot-path queries.
- **Migrations:** Alembic only, RLS policies inside migrations.

### 6.6 Caching levels

| Level | Holds | Cost |
|---|---|---|
| In-process memory | Active session's agent config, prompt, vocabulary, ONNX model | 0 ms |
| Redis | Exact-match answer hashes, answer-cache hot copy, rate limits, job progress | ~1 ms |
| PostgreSQL | Source of truth, including `answer_cache` | ~2–10 ms |

Cache entries link to fact ids and carry the same release range as facts. A changed fact ends its linked entries in the new release; the live version keeps its own entries until the new version is published. Redis keys include `workspace_id` and the release number.

### 6.7 Connections and runtime

- Persistent **httpx AsyncClient (HTTP/2, keep-alive)** per provider, created at startup. This avoids a 50–150 ms TLS handshake per call.
- `voice-agent` warms up at session start: loads agent config and vocabulary, opens provider streams.
- `uvloop`, `orjson` responses.
- **Never block the event loop:** CPU-heavy work (PDF parsing, trafilatura, batch embedding) runs only in `worker`; anything unavoidable in `api` uses a thread or process pool.

### 6.8 Workers and jobs

| Queue | Jobs | Concurrency |
|---|---|---|
| `ingest` | Crawl, parse, clean, chunk | 2–4 |
| `extract` | Per-category fact extraction, missing/conflict detection | 2 |
| `embed` | Embed chunks and cache entries (same ONNX model) | 1–2 |
| `tests` | Generate scenarios, run simulated conversations | 1–2, matched to the live model's rate limit |
| `grade` | Grader model calls, scoring, reports | Matched to the free-tier rate limit |
| cron | Re-crawl *(later)*, cleanup, nightly backup | 1 |

- Every job takes `workspace_id` first and opens a tenant-scoped session.
- Jobs are **idempotent** (safe to retry) and report progress to Redis; the dashboard reads it (polling, or WebSocket later).
- Test runs call the same Answer Engine with `channel=test`; never counted as usage.

### 6.9 Provider abstraction

```python
class LLM(Protocol):
    async def stream(self, messages, *, tools=None, max_tokens, timeout) -> AsyncIterator[Token]: ...
class Embedder(Protocol):
    async def embed(self, texts: list[str]) -> list[Vector]: ...
class Reranker(Protocol):
    async def rerank(self, query: str, docs: list[str], *, timeout) -> list[Score]: ...
class STT(Protocol): ...   # streaming, interim results, phrase hints
class TTS(Protocol): ...   # streaming, sentence-level input
```

- Choice per environment and per workspace through configuration; free tier → paid tier is a config change.
- Each capability has a timeout and a fallback (e.g. LLM A → LLM B → apologetic handoff).
- Every call is traced (model, latency, tokens, cost).
- **Fake providers** for unit tests and CI.

### 6.10 Cross-cutting

| Concern | Choice |
|---|---|
| Config | pydantic-settings, all from environment variables (12-factor) |
| Logging | structlog JSON with `request_id`, `workspace_id`, `trace_id` |
| Tracing | Langfuse spans: `vad_end → stt_final → cache → fact_lookup → retrieve → rerank → llm_first_token → tts_first_audio` |
| Rate limits | Redis, per widget and per workspace |
| Tooling | uv, ruff (lint + format), mypy, pytest + pytest-asyncio |

---

## 7. Request Flows

### 7.1 Ingestion (offline)

*Figure 4: From source to approved knowledge.*

```mermaid
flowchart TB
    A[Owner adds URL or files] --> B[api stores source, enqueues ingest]
    B --> C[httpx fetch: robots.txt, same domain, limits, SSRF guard]
    C --> D[trafilatura, or Playwright for JS-only pages]
    B --> E[PyMuPDF or python-docx, warn on non-Unicode Bangla]
    D & E --> F[Page hashes and structure-aware chunks, status: pending review]
    F --> G[extract: facts, missing and conflict flags]
    F --> H[embed: vectors and trigram index]
    G & H --> I[Owner or reviewer approves facts and source text]
    I --> J[New knowledge release]
    J --> K[New agent version and test run]
    J --> L[Answer-cache entries from approved Q and A]
```

Text that is not approved is stored and embedded, but never retrieved ([ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md)).

### 7.2 Chat turn
Widget → WebSocket → `api` → Answer Engine → tokens streamed back → message stored with sources. Live staff takeover *(later)* uses the same socket.

### 7.3 Voice turn

*Figure 5: One voice turn.*

```mermaid
flowchart TB
    A[Customer speaks] --> B[Interim STT text]
    B --> C[Answer Engine starts early]
    A --> D[VAD end of turn, tuned for Bangla pauses]
    D --> E[Final STT text]
    C & E --> F{Same meaning?}
    F -->|yes| G[Rerank, LLM stream]
    F -->|no| H[Run again with final text] --> G
    G --> I[TTS speaks the first sentence while the LLM continues]
    I -->|customer interrupts| J[Stop TTS, cancel LLM]
```

### 7.4 Test run

*Figure 6: One test run.*

```mermaid
flowchart TB
    A[Run tests, or a new version after a change] --> B[Generate scenarios in bn, en, mixed]
    B --> C[Simulated caller talks to the Answer Engine, several turns]
    C --> D[grade queue: fixed checks, then grader model]
    D --> E[Readiness Score, critical and reviewer gates]
    E --> F[Report stored in SeaweedFS]
```

A run that sets a Readiness Score uses the **live LLM and settings** for the agent. The simulated caller uses Ollama during development, and a hosted free-tier model for the `v1.0` demo and on the server ([ADR-0005](../03-decisions/adr/0005-hybrid-llm-hosting.md)).

### 7.5 Handoff
Trigger (request, frustration, sensitive/urgent topic, repeated "unknown") → collect name, phone, issue → `Handoff` row → email to staff → dashboard list. *(Later: live takeover; voice callback.)*

---

## 8. Latency Budget

| Step | Budget (p50) | Notes |
|---|---:|---|
| VAD end-of-turn | 300 ms | Tune with real Bangla recordings |
| STT final | 250 ms | Streaming; vocabulary as phrase hints |
| Our backend work | 20–60 ms | Parallel; mostly overlapped with STT |
| Rerank (when not skipped) | ≤ 120 ms | Hard timeout; on a small shared CPU, expect frequent skips. Measure. |
| LLM first token | 400 ms | Fast hosted model, prompt caching |
| TTS first audio | 200 ms | Sentence streaming; cached fixed phrases |
| Network | 50–80 ms | VPS in Singapore |
| **Total** | **≈ 1.2–1.4 s** | Cache/fact hits: **≈ 0.8 s** |

Optimizations in place: streaming everywhere, parallel answer path, speculative retrieval, local query embedding, exact + semantic answer cache, fact lookup, single-query hybrid search, conditional reranker, prompt caching, short voice answers, session warm-up, persistent HTTP/2 connections, cached TTS phrases, filler audio for tool calls, everything co-located on one VPS. Every step is measured in Langfuse (p50/p95); changes are judged by those numbers.

---

## 9. Data Architecture

### 9.1 Tenant isolation with RLS

```sql
ALTER TABLE knowledge_chunk ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_chunk FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON knowledge_chunk
  USING (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)
  WITH CHECK (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid);
```

- The app role has no `BYPASSRLS`; each request/job runs `SET LOCAL app.workspace_id`.
- If no workspace is set, the policy matches no rows.
- Child tables (`agent_version`, `test_run`, `widget`, `handoff`, …) store their own `workspace_id`; `workspace` is filtered by its `id`.
- **Before the workspace is known:** users read only their own memberships through `app.user_id`; widgets use `resolve_widget(public_key)`; the scheduler uses `list_workspace_ids()`. Details: [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md).
- Admin and migration tasks use a separate role.
- CI tests and verification isolation scenarios both prove cross-tenant reads return nothing.

### 9.2 Tables
As in the blueprint, Section 10, plus:
- `answer_cache` (id, workspace_id, question, question_hash, question_embedding, answer, linked_fact_ids, approved_by, test_result_id, release_from, release_to).
- `knowledge_release` (id, workspace_id, number, created_by, created_at).

`extracted_fact`, `knowledge_chunk`, and `answer_cache` rows are valid in release `R` when `release_from <= R AND (release_to IS NULL OR release_to > R)`. Each `agent_version` points to one release ([ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md)).

### 9.3 Indexes
- B-tree `(workspace_id, …)` on every tenant table.
- `knowledge_chunk.embedding` and `answer_cache.question_embedding`: HNSW (cosine), used only for large tenants.
- `knowledge_chunk.content`: GIN `gin_trgm_ops`.
- `answer_cache (workspace_id, question_hash, release_from)`: unique.

---

## 10. Security

- **Auth:** Google OAuth → opaque session token in an `httpOnly`, `Secure`, `SameSite=Lax` cookie (stored hashed in `session`, so sign-out is immediate) on the shared parent domain; CSRF protection on state-changing routes.
- **Widget:** public key + allowed-domain (`Origin`) check on chat connections and voice-token requests; Redis rate limits.
- **Crawler:** SSRF guard (private ranges, localhost, metadata IPs, re-check after redirects), size and time limits.
- **Prompt injection:** crawled/uploaded text is quoted data, never instructions; injection scenarios in every suite.
- **Secrets:** environment variables only; never reach the browser or the LLM.
- **Server:** SSH keys only, no password login; firewall open only for 22 (restricted), 80, 443, and LiveKit's ports; automatic security updates.
- **Recordings:** consent notice; retention per workspace; signed URLs only.
- **Free tiers:** demo data only. Real customer or bank data needs paid tiers whose terms exclude training on our data, and Langfuse self-hosted (traces contain conversations).

---

## 11. Deployment: Laptops First, Then Contabo VPS + Vercel

`v1.0` is built, tested, and shown on laptops with Docker Compose. Everything in this section happens **after `v1.0`** (tasks REL-1, REL-4, and REL-2), unless it says otherwise. Decision: [ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md).

### 11.1 Why this setup

| Requirement | Contabo VPS | Vercel (frontend) | Render free (rejected) |
|---|---|---|---|
| Always-on workers and voice agent | Yes | n/a | No (sleeps after idle; workers paid) |
| WebSockets, long sessions | Yes | n/a | Limited by sleep |
| UDP for WebRTC | Expected; confirm before buying | n/a | No |
| PostgreSQL with pgvector | Yes (in Docker, on the VPS) | n/a | Free DB time-limited |
| Near Bangladesh | Singapore | Global CDN | Limited regions |
| Cost | Low monthly price, only after `v1.0` | $0 (Hobby: non-commercial) | $0 but unusable for voice |

### 11.2 The VPS
- **Planned size:** Contabo Cloud VPS 6: **6 vCPU / 12 GB RAM**, NVMe storage, x86-64. The vCPUs are shared with other customers, so speed can vary.
- **Region:** Singapore.
- **OS:** Ubuntu LTS + Docker Engine + Compose plugin.
- **Before `v1.0`:** run the full stack on a laptop with the memory limits in 11.3 and record the real use (REL-3). Use that to confirm the size.
- **Contract:** one month first. Check the final price, fees, and cancellation notice in the order form.

### 11.3 Services on the VPS (production Compose)

| Service | Memory limit (approx.) | Notes |
|---|---:|---|
| `caddy` | 128 MB | HTTPS (Let's Encrypt) for `api.<domain>`, `files.<domain>`, and `livekit.<domain>` |
| `api` | 1.25 GB | Includes the ONNX embedding model |
| `voice-agent` | 1.5 GB | ONNX model + VAD; highest CPU priority |
| `worker` | 2 GB | One Chromium page at a time, parsing, batch embedding |
| `scheduler` | 128 MB | arq cron |
| `db` (PostgreSQL + pgvector) | 2 GB | Tuned `shared_buffers`, `work_mem` |
| `redis` | 256 MB | AOF persistence on |
| `seaweedfs` | 512 MB | Documents, recordings, reports |
| `livekit` | 512 MB | Self-hosted; embedded TURN for strict networks |

Total ≈ 8.3 GB of 12 GB. The rest is for the operating system, file cache, and short peaks. These are starting values: measure them on a laptop in REL-3, then adjust them on the server in REL-2. Ollama does not run on the server. The CPU is shared, so don't start large crawls or test runs during a live demo. `voice-agent` and `api` get CPU priority (Compose `cpus` / `cpu_shares`).

### 11.4 Docker images
- Laptops and the server are both x86-64, so one `linux/amd64` image works on both.
- GitHub Actions builds the images on `main` and pushes them to GitHub Container Registry. The server only pulls images.

### 11.5 Networking
- **Domain:** online, the frontend and API are on different hosts, so sign-in cookies need one shared custom domain (on a laptop both use `localhost`, so none is needed):
  - `app.<domain>` → Vercel (dashboard + public site)
  - `cdn.<domain>` or Vercel path → `agent.js`
  - `api.<domain>` → VPS (Caddy → `api`)
  - `files.<domain>` → VPS (Caddy → SeaweedFS S3 port), only for short-lived signed URLs (NFR-S-07)
  - `livekit.<domain>` → VPS (LiveKit, TLS via Caddy or LiveKit's own config)
- **Firewall:** allow only the ports below. Docker can open published ports past `ufw`, so publish only the ports Caddy and LiveKit need, and check from outside with a port scan of our own server.
- Ports: 80/443 (TCP), LiveKit signalling over 443 via Caddy, LiveKit RTC UDP range and TURN ports as configured; SSH 22 restricted.

### 11.6 Deployment flow
This starts working in REL-1. Before that, a merge to `main` only runs the checks and builds the images.

*Figure 7: Deployment.*

```mermaid
flowchart TB
    A[PR merged to main] --> B[GitHub Actions: lint and tests]
    B --> C[Build images, push to ghcr.io, tag = git sha]
    C --> D[SSH to VPS: docker compose pull]
    D --> E[alembic upgrade head, then docker compose up -d]
    E --> F{Health checks pass?}
    F -->|no| G[Redeploy the previous tag]
    F -->|yes| H[Done]
    A --> I[Vercel deploys the frontend]
```

Once the repository is connected to Vercel (REL-1), Vercel also makes a preview deployment for every PR.

### 11.7 Backups and resilience
- Nightly `pg_dump` and SeaweedFS sync (scheduler job) to **S3-compatible storage outside the VPS**, for example Cloudflare R2 (choose it in REL-4); keep 7 daily + 4 weekly.
- Restore tested once before real users depend on the server (REL-4).
- **Single machine:** acceptable for the course and early pilots; the 12-factor design lets us split DB/Redis/LiveKit onto managed services later without code changes.

### 11.8 Environments

| Environment | Where | Models | Observability |
|---|---|---|---|
| Local | Laptops, Docker Compose (x86-64) | Ollama + fake providers; hosted free tier for quality checks | Langfuse Cloud (dev project) |
| CI | GitHub Actions | Fake providers | Test reports |
| `v1.0` demo | A laptop, Docker Compose with the production memory limits | Hosted free tiers for live, tests, and grading | Langfuse Cloud (dev project) |
| Production (after `v1.0`) | Contabo VPS + Vercel | Hosted free tiers for live, tests, and grading | Langfuse Cloud (prod project) |

### 11.9 Showing `v1.0` on a laptop
- **Browser:** open the dashboard and the demo page on `localhost` in Chrome or Firefox. Both accept `Secure` cookies and the microphone there without HTTPS.
- **Demo websites:** the crawler refuses `localhost` and private addresses (NFR-S-04), and we never turn that off. Publish the demo shop, bank, and Islamic pages as a free public static site (for example GitHub Pages), and crawl that. To show change detection, edit a price there and re-crawl.
- **Widget:** open a local copy of the demo page with the embed code, and add `localhost` to the widget's allowed domains.
- **A second device** (phone or another laptop) needs HTTPS for the microphone. Use Caddy with a local certificate that the device trusts.
- **Models:** use the hosted free tiers for the agent, the simulated caller, and the grader, so the memory check matches the server. Ollama stays off.

---

## 12. Repository Layout

```
kothok/
├── frontend/               Next.js app (public site + dashboard)
├── widget/                 Preact agent.js
├── backend/
│   ├── app/                core/ · providers/ · modules/ · verticals/ · main.py · worker.py · voice.py
│   ├── alembic/
│   ├── tests/
│   ├── pyproject.toml      (uv)
│   └── Dockerfile          one image; command selects api / worker / scheduler / voice
├── benchmark/              Bangla benchmark scripts and test set
├── deploy/
│   ├── docker-compose.prod.yml   production changes on top of the base file: memory limits, Caddy, no dev settings
│   ├── Caddyfile
│   └── livekit.yaml
├── docs/
├── docker-compose.yml      base: all services, used on laptops and the server (profiles: ai, voice)
├── docker-compose.override.yml   development only: hot reload, exposed ports
├── Makefile
└── .env.example
```

One backend image runs all four process types; only the start command differs. That guarantees `api`, `worker`, and `voice-agent` always run the same Answer Engine version.

---

## 13. Risks

| Risk | Mitigation |
|---|---|
| Online problems (HTTPS, cookies, voice) appear late, after `v1.0` | Settings only in environment variables; test voice between two devices early; buy the VPS at least a week before any online demo |
| Contabo does not accept our card | Ask the bank to turn on international payments; fallback to a Bangladeshi KVM VPS with the same Compose |
| Shared VPS CPU is slow at busy hours | Pay monthly; measure CPU steal in the first days; move LiveKit or the whole server if voice suffers |
| Free-tier rate limits stall test runs | Ollama for simulated callers on laptops; rate-limited `tests` and `grade` queues; small default suites |
| 6 vCPU / 12 GB is too small under load | No Ollama on the server; CPU priority for live processes; load test (REL-2); fallback VPS |
| arq is in maintenance-only mode | Acceptable for the course; review before pilots |
| VAD cuts off Bangla speakers | Tune with real recordings; measure false end-of-turn rate |
| Reranker too slow on the server's shared CPU | Skip rule + timeout; measure skip rate; chat-only if voice rarely benefits |
| Local embedding model weak in Bangla | Benchmark picks the model; fall back to a hosted embedding for documents and accept slower queries |
| RLS misconfiguration | `FORCE ROW LEVEL SECURITY`; no-BYPASSRLS role; isolation tests in CI |
| Provider outage or quota exhausted | Fallback provider; graceful message + handoff |
| Single VPS failure | Backups off the machine; tested restore; redeploy anywhere with Compose |
| Vercel Hobby is non-commercial | Fine for the course; paid plan or self-host the frontend on the VPS when selling |

---

## 14. Open Items

- [ ] Run the **Bangla benchmark**: live LLM, grader LLM, embedding model (must run as ONNX on CPU), reranker, STT, TTS.
- [ ] After `v1.0`: confirm the VPS size from laptop measurements, then buy one month of the Contabo VPS in Singapore.
- [ ] After `v1.0`: buy or obtain a domain; set DNS for `app`, `api`, `files`, `livekit`.
- [ ] Confirm current free-tier limits and data-use terms for chosen providers.
- [ ] Tune the answer-cache threshold, reranker skip margin, and exact-vs-HNSW chunk threshold on the test set.
- [ ] Decide email or SSO login for bank staff *(later)*.
