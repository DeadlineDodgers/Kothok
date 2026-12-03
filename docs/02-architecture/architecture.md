# System Architecture: Kothok

**Version:** 1.1 · 2 December 2026 (v1.0: 1 December 2026)
**Based on:** [blueprint.md](../00-overview/blueprint.md) (v3.0) and [feature-plan.md](../00-overview/feature-plan.md)
**Scope:** Course build (3 weeks) and the MVP that follows it. Items marked *(later)* are designed for but not built in the course.

**Changes in v1.1:** frontend stack decided; full backend design (Section 6); latency reasoning; deployment on **Oracle Cloud Always Free + Vercel** (Section 11); repository layout by domain module; Langfuse moved to its cloud free tier by default.

---

## 1. Goals and Constraints

| Goal | Target |
|---|---|
| Voice latency | First audio **≈ 1–1.5 s** after the customer stops speaking (p50); p95 under 2.5 s |
| Chat latency | First streamed token **< 1 s** (p50) |
| Correctness | Answers only from approved, workspace-scoped content; "I don't know" + handoff otherwise |
| Isolation | Zero cross-business data access, enforced in code **and** in the database |
| Language | Bangla, English, Banglish, both in conversations and in the dashboard UI |
| Cost | **$0/month** for the course: free tiers, Oracle Always Free, local models |
| Portability | Same Docker Compose on laptops and the server; managed services swappable by configuration |

**Constraints:** a 3-person team, 3 weeks, laptops with 16 GB RAM and a 4 GB AMD GPU (CPU inference), users in Bangladesh, production server on **ARM64** (Oracle Ampere).

---

## 2. Decision Summary

| Area | Decision | Main reason | Rejected alternatives |
|---|---|---|---|
| Voice pipeline | **Cascaded:** streaming STT → LLM → streaming TTS | Best Bangla provider per layer; every answer can be grounded and verified | Speech-to-speech realtime models |
| Voice runtime | **LiveKit** server + LiveKit Agents (Python) | WebRTC, VAD, barge-in, self-hostable | Own audio stack |
| LLM hosting | **Hybrid:** hosted API (free tier first) for live conversations; **Ollama** for development and batch | Fast live answers; free unlimited batch work | Local-only, hosted-only |
| Grader | **Different hosted model** from the agent, rate-limited queue | Agent doesn't grade its own homework | Same model; local judge |
| Backend shape | **Modular monolith**, one Python package, **organised by domain module**, run as 4 process types | No network hops between parts; matches feature ownership | Microservices; layer-based folders |
| Backend framework | **FastAPI** (async), uvloop, orjson | Same language as AI code; OpenAPI | — |
| DB access | **SQLAlchemy 2.0 async + asyncpg** for CRUD; **hand-written SQL** for the retrieval hot path | Fast to build, full control where speed matters | SQLModel; raw SQL everywhere |
| Voice ↔ Answer Engine | **Imported in-process** by the voice agent | No network hop; identical code to what we verify | Calling the API over HTTP |
| Query embedding | **Local quantized multilingual model (ONNX, CPU)** in `api` and `voice-agent` | ~10–30 ms vs ~80–200 ms for a hosted call | Hosted embedding API on the hot path |
| Python tooling | **uv + ruff + mypy + pytest** | Fast builds, lockfile, one lint tool | Poetry, pip |
| Database | **PostgreSQL + pgvector + pg_trgm** | Data, vectors, Bangla-tolerant keyword search in one place | Qdrant |
| Tenant isolation | **Shared tables + `workspace_id` + Row-Level Security** | Simple; a code bug still can't leak data | Schema/database per tenant *(DB per tenant: possible Enterprise option later)* |
| Jobs | **arq** on Redis (+ arq cron as scheduler) | Async, small | Celery, RQ |
| Chat transport | **WebSocket** | Streaming; live staff takeover later | SSE |
| Crawler | **httpx + trafilatura first, Playwright fallback** (Crawl4AI) | ~10× faster for normal pages | Selenium |
| Retrieval | **Exact cache + semantic cache + fact lookup + hybrid search, run in parallel** → reranker → LLM | Fastest correct answer wins | Sequential pipeline; vector-only |
| Reranker | **Chat and voice**, skipped on a clear winner, hard ~120 ms timeout | Accuracy without breaking the voice budget | Chat only; never |
| File storage | **MinIO** (S3 API) on the server; backups to Oracle Object Storage | Co-located and free; S3 API keeps us portable | Local disk |
| Tracing | **Langfuse Cloud (free tier)** by default; self-host on the server optional | Self-hosted Langfuse needs ClickHouse and more, too heavy for laptops | Prometheus only; logs only |
| Auth | **Google OAuth** (Authlib) in FastAPI → our session JWT in an httpOnly cookie; our own roles | No passwords stored; roles stay ours | Clerk/Auth0, Auth.js |
| Frontend | **Next.js (one app)** + TypeScript, Tailwind + shadcn/ui, TanStack Query, react-hook-form + zod, next-intl (Bangla/English) | SEO public pages + dashboard in one codebase | Vite SPA; separate landing site |
| Widget | **Preact + Shadow DOM**, LiveKit client lazy-loaded | Tiny, can't break the host site's CSS | Vanilla TS; iframe |
| Deployment | **Vercel (frontend + widget CDN)** + **Oracle Cloud Always Free ARM VM** in Singapore or Mumbai (everything else) | $0; all latency-critical parts on one machine near Bangladesh; no cold starts; UDP allowed | Render free (sleeps, no free workers, no UDP); Vercel for backend (no WebSockets/workers) |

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

```
                    ┌───────────────── Vercel (free) ──────────────────┐
 Owner / staff ────►│ Next.js: public site (SSR) + dashboard (client)   │
 (Google sign-in)   │ agent.js widget served from the CDN               │
                    └───────────────────────────────────────────────────┘
                           │ REST /api/v1          ▲
 End customer on ──────────┼── WebSocket chat ─────┘ (widget)
 business website          │                         WebRTC voice (UDP)
                           ▼                               │
 ┌──────────── Oracle Always Free VM (ARM, Singapore/Mumbai), Docker Compose ────────────┐
 │ Caddy (HTTPS) ─► api (FastAPI)        worker (arq)       scheduler (arq cron)          │
 │                  REST, WebSocket,     crawl, parse,      re-crawl, cleanup,            │
 │                  Answer Engine        extract, embed,    backups                       │
 │                                       tests, grading                                   │
 │   livekit-server ◄──► voice-agent (LiveKit Agents + Answer Engine in-process)          │
 │   PostgreSQL (pgvector, pg_trgm, RLS) · Redis · MinIO · Ollama (batch only)            │
 └───────────────────────────────┬──────────────────────────────────────────────────────┘
                                 ▼
        Hosted LLM / grader / STT / TTS (free tiers) · Langfuse Cloud · Oracle Object Storage (backups)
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
widget/                     Preact + Shadow DOM → agent.js (target < ~50 KB before voice)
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
| `scheduler` | Background | arq cron: re-crawl, cleanup, backups | — |

Each container has **CPU and memory limits** so a heavy test run cannot steal CPU from `voice-agent` on the shared VM.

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

```
HTTP request
 → middleware: request id → session cookie → user → workspace membership
               → DB transaction with SET LOCAL app.workspace_id (RLS active)
 → router   (HTTP only: Pydantic validation, status codes)
 → service  (business rules: approved facts only, reviewer gates, versioning)
 → database (SQLAlchemy async; RLS guarantees isolation)
 → long work? enqueue arq job with workspace_id → return job id
```

- Routers hold no business logic; services know nothing about HTTP.
- One error format: `{ "code": "...", "message": "...", "details": {...} }`, mapped in one exception handler.
- API versioned under `/api/v1`; OpenAPI is the contract for the frontend.
- Dependencies: `Depends(current_user)`, `Depends(require_role("reviewer"))`, `Depends(tenant_session)`.
- IDs: UUIDv7 (time-sortable); timestamps in UTC.

### 6.4 Answer Engine: parallel, not sequential

```
question (chat text, or interim/final STT text)
  ├─ exact cache: hash(normalized text) in Redis                    ~1 ms   ─┐
  ├─ embed question with the local ONNX model                       ~10–30 ms │
  │    ├─ semantic cache (answer_cache, pgvector)                   ~5 ms     ├─ first sufficient result wins;
  │    └─ hybrid retrieval: ONE SQL query (vector ∥ trigram → RRF)  ~10–20 ms │  the rest are cancelled
  └─ fact intent match → SQL on approved facts                      ~5 ms   ─┘
then (only for retrieval results):
  rerank (skip if clear winner; hard timeout ~120 ms) → LLM stream with sources
no grounding → "আমি নিশ্চিত না…" + handoff + UnansweredQuestion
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
- **RLS:** `SET LOCAL` per transaction; policies compare the indexed `workspace_id`; app role has no `BYPASSRLS`.
- **Pools:** asyncpg pool per process (small warm pool for `voice-agent`); statement timeouts on hot-path queries.
- **Migrations:** Alembic only, RLS policies inside migrations.

### 6.6 Caching levels

| Level | Holds | Cost |
|---|---|---|
| In-process memory | Active session's agent config, prompt, vocabulary, ONNX model | 0 ms |
| Redis | Exact-match answer hashes, answer-cache hot copy, rate limits, job progress | ~1 ms |
| PostgreSQL | Source of truth, including `answer_cache` | ~2–10 ms |

Cache entries link to fact ids; approving a fact change invalidates linked entries.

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
| `tests` | Generate scenarios, run simulated conversations | 2 |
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

```
Owner adds URL/files → API stores Source rows → enqueue ingest
ingest:  httpx fetch (robots.txt, same domain, limits, SSRF guard) → trafilatura
         → Playwright fallback for JS-only pages → PyMuPDF / python-docx
         (detect non-Unicode Bangla fonts → warn) → page hashes → structure-aware chunks
→ extract: per-category facts (JSON schema) + missing/conflict flags
→ embed:   chunk vectors (ONNX model) + trigram index
Owner / reviewer approves facts → answer-cache entries built from approved Q/A
```

### 7.2 Chat turn
Widget → WebSocket → `api` → Answer Engine → tokens streamed back → message stored with sources. Live staff takeover *(later)* uses the same socket.

### 7.3 Voice turn

```
customer speaks → VAD end-of-turn (tuned for Bangla pauses)
interim STT text → Answer Engine starts in parallel (speculative)
final STT text   → confirm or re-run → rerank → LLM stream
first sentence   → TTS streams while the LLM continues
customer interrupts → stop TTS, cancel LLM (barge-in)
```

### 7.4 Test run

```
"Run tests" → enqueue tests → scenarios (facts, unknowns, conflicts, vertical templates,
isolation probes, bn/en/mixed) → simulated caller (Ollama) ⇄ Answer Engine, multi-turn
→ enqueue grade (rate-limited): deterministic checks → grader model
→ Readiness Score + critical/reviewer gates → report in MinIO
```

### 7.5 Handoff
Trigger (request, frustration, sensitive/urgent topic, repeated "unknown") → collect name, phone, issue → `Handoff` row → email to staff → dashboard list. *(Later: live takeover; voice callback.)*

---

## 8. Latency Budget

| Step | Budget (p50) | Notes |
|---|---:|---|
| VAD end-of-turn | 300 ms | Tune with real Bangla recordings |
| STT final | 250 ms | Streaming; vocabulary as phrase hints |
| Our backend work | 20–60 ms | Parallel; mostly overlapped with STT |
| Rerank (when not skipped) | ≤ 120 ms | Hard timeout; on a small ARM CPU, expect frequent skips. Measure. |
| LLM first token | 400 ms | Fast hosted model, prompt caching |
| TTS first audio | 200 ms | Sentence streaming; cached fixed phrases |
| Network | 50–80 ms | VM in Singapore/Mumbai |
| **Total** | **≈ 1.2–1.4 s** | Cache/fact hits: **≈ 0.8 s** |

Optimizations in place: streaming everywhere, parallel answer path, speculative retrieval, local query embedding, exact + semantic answer cache, fact lookup, single-query hybrid search, conditional reranker, prompt caching, short voice answers, session warm-up, persistent HTTP/2 connections, cached TTS phrases, filler audio for tool calls, everything co-located on one VM. Every step is measured in Langfuse (p50/p95); changes are judged by those numbers.

---

## 9. Data Architecture

### 9.1 Tenant isolation with RLS

```sql
ALTER TABLE knowledge_chunk ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_chunk FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON knowledge_chunk
  USING (workspace_id = current_setting('app.workspace_id')::uuid)
  WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid);
```

- The app role has no `BYPASSRLS`; each request/job runs `SET LOCAL app.workspace_id`.
- Admin and migration tasks use a separate role.
- CI tests and verification isolation scenarios both prove cross-tenant reads return nothing.

### 9.2 Tables
As in the blueprint, Section 10, plus `answer_cache` (id, workspace_id, question, question_hash, question_embedding, answer, linked_fact_ids, approved_by, test_result_id, valid).

### 9.3 Indexes
- B-tree `(workspace_id, …)` on every tenant table.
- `knowledge_chunk.embedding` and `answer_cache.question_embedding`: HNSW (cosine), used only for large tenants.
- `knowledge_chunk.content`: GIN `gin_trgm_ops`.
- `answer_cache.question_hash`: unique per workspace.

---

## 10. Security

- **Auth:** Google OAuth → session JWT in an `httpOnly`, `Secure`, `SameSite=Lax` cookie on the shared parent domain; CSRF protection on state-changing routes.
- **Widget:** public key + allowed-domain (`Origin`) check on chat connections and voice-token requests; Redis rate limits.
- **Crawler:** SSRF guard (private ranges, localhost, metadata IPs, re-check after redirects), size and time limits.
- **Prompt injection:** crawled/uploaded text is quoted data, never instructions; injection scenarios in every suite.
- **Secrets:** environment variables only; never reach the browser or the LLM.
- **Server:** SSH keys only, no password login; firewall open only for 22 (restricted), 80, 443, and LiveKit's ports; automatic security updates.
- **Recordings:** consent notice; retention per workspace; signed URLs only.
- **Free tiers:** demo data only. Real customer or bank data needs paid tiers whose terms exclude training on our data, and Langfuse self-hosted (traces contain conversations).

---

## 11. Deployment: Oracle Cloud Always Free + Vercel

### 11.1 Why this setup

| Requirement | Oracle Always Free VM | Vercel (frontend) | Render free (rejected) |
|---|---|---|---|
| Always-on workers and voice agent | Yes | n/a | No (sleeps after idle; workers paid) |
| WebSockets, long sessions | Yes | n/a | Limited by sleep |
| UDP for WebRTC | Yes | n/a | No |
| PostgreSQL with pgvector | Yes (in Docker, on the VM) | n/a | Free DB time-limited |
| Near Bangladesh | Singapore / Mumbai | Global CDN | Limited regions |
| Cost | $0 | $0 (Hobby: non-commercial) | $0 but unusable for voice |

### 11.2 Oracle VM
- **Shape:** Ampere A1 (ARM64), Always Free allowance of up to **4 OCPU / 24 GB RAM** (one VM using all of it), with boot/block storage within the free limit.
- **Home region:** pick **Singapore or Mumbai at sign-up**. Always Free resources exist only in the home region, and it cannot be changed later. Measure latency from Chattogram/Dhaka to both before deciding if possible.
- **OS:** Ubuntu LTS (ARM64) + Docker Engine + Compose plugin.

### 11.3 Services on the VM (production Compose)

| Service | Memory limit (approx.) | Notes |
|---|---:|---|
| `caddy` | 128 MB | HTTPS (Let's Encrypt) for `api.<domain>` and `livekit.<domain>` |
| `api` | 1.5 GB | Includes the ONNX embedding model |
| `voice-agent` | 2 GB | ONNX model + VAD; highest CPU priority |
| `worker` | 3 GB | Playwright/Chromium, parsing, batch embedding |
| `scheduler` | 256 MB | arq cron |
| `db` (PostgreSQL + pgvector) | 4 GB | Tuned `shared_buffers`, `work_mem` |
| `redis` | 512 MB | AOF persistence on |
| `minio` | 512 MB | Documents, recordings, reports |
| `livekit` | 1 GB | Self-hosted; embedded TURN for strict networks |
| `ollama` | 6 GB | Optional; batch simulation only, small models |

Total ≈ 19 GB of 24 GB, leaving headroom. `voice-agent` and `api` get CPU priority (Compose `cpus` / `cpu_shares`).

### 11.4 ARM64 implications
- Laptops are x86-64, the server is ARM64, so **images are built multi-arch** (`docker buildx`, `linux/amd64,linux/arm64`) in GitHub Actions and pushed to GitHub Container Registry. The VM only pulls images.
- Every third-party image we use publishes ARM64 builds (verify each pinned tag once when setting up): pgvector, Redis, MinIO, LiveKit server, Caddy, Ollama.
- Python wheels: onnxruntime, asyncpg, and Playwright's Chromium all support Linux ARM64; caught early by the CI ARM build.

### 11.5 Networking
- **Domain:** a custom domain is required for cookies to work between frontend and API:
  - `app.<domain>` → Vercel (dashboard + public site)
  - `cdn.<domain>` or Vercel path → `agent.js`
  - `api.<domain>` → VM (Caddy → `api`)
  - `livekit.<domain>` → VM (LiveKit, TLS via Caddy or LiveKit's own config)
- **Oracle firewall has two layers:** open ports in the **VCN security list** *and* in the VM's own firewall (Oracle's Ubuntu images ship with restrictive iptables rules). This is a common reason "the port is open but nothing connects".
- Ports: 80/443 (TCP), LiveKit signalling over 443 via Caddy, LiveKit RTC UDP range and TURN ports as configured; SSH 22 restricted.

### 11.6 Deployment flow
```
PR merged to main → GitHub Actions:
  lint + tests → build multi-arch images → push to ghcr.io (tag = git sha)
  → SSH to VM → docker compose pull && docker compose up -d → alembic upgrade head
  → health checks; on failure, redeploy the previous tag
Frontend: Vercel deploys main automatically (preview deployments for every PR).
```

### 11.7 Backups and resilience
- Nightly `pg_dump` and MinIO sync (scheduler job) to **Oracle Object Storage** (S3-compatible, within the free allowance) or Cloudflare R2; keep 7 daily + 4 weekly.
- Restore tested once before the demo.
- **Risks specific to Always Free:**
  - *No capacity* for A1 in the home region at sign-up: retry at different times or availability domains. Fallback: the same Compose file on a student-credit VPS (DigitalOcean via the GitHub Student Developer Pack, or Azure for Students).
  - *Idle reclamation:* Oracle may reclaim Always Free VMs with very low usage. Upgrading the account to Pay-As-You-Go (still $0 within Always Free limits, card required) avoids it. Otherwise, normal use plus nightly jobs keeps it active.
  - *Single machine:* acceptable for the course and early pilots; the 12-factor design lets us split DB/Redis/LiveKit onto managed services later without code changes.

### 11.8 Environments

| Environment | Where | Models | Observability |
|---|---|---|---|
| Local | Laptops, Docker Compose (x86-64) | Ollama + fake providers; hosted free tier for quality checks | Langfuse Cloud (dev project) |
| CI | GitHub Actions | Fake providers | Test reports |
| Demo / production | Oracle VM (ARM64) + Vercel | Hosted free tiers for live; Ollama for batch | Langfuse Cloud (prod project) |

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
│   ├── docker-compose.prod.yml
│   ├── Caddyfile
│   └── livekit.yaml
├── docs/
├── docker-compose.yml      local development (profiles: ai, voice)
├── docker-compose.override.yml
├── Makefile
└── .env.example
```

One backend image runs all four process types; only the start command differs. That guarantees `api`, `worker`, and `voice-agent` always run the same Answer Engine version.

---

## 13. Risks

| Risk | Mitigation |
|---|---|
| Oracle A1 capacity unavailable | Retry; fallback to student-credit VPS with the same Compose |
| Oracle reclaims an idle VM | Pay-As-You-Go upgrade ($0 within limits) or steady activity; nightly backups |
| x86 laptop vs ARM server differences | Multi-arch CI builds; ARM image tested in CI |
| Free-tier rate limits stall test runs | Ollama for simulated callers; rate-limited `grade` queue; small default suites |
| VAD cuts off Bangla speakers | Tune with real recordings; measure false end-of-turn rate |
| Reranker too slow on ARM CPU | Skip rule + timeout; measure skip rate; chat-only if voice rarely benefits |
| Local embedding model weak in Bangla | Benchmark picks the model; fall back to a hosted embedding for documents and accept slower queries |
| RLS misconfiguration | `FORCE ROW LEVEL SECURITY`; no-BYPASSRLS role; isolation tests in CI |
| Provider outage or quota exhausted | Fallback provider; graceful message + handoff |
| Single VM failure | Backups off the machine; tested restore; redeploy anywhere with Compose |
| Vercel Hobby is non-commercial | Fine for the course; paid plan or self-host the frontend on the VM when selling |

---

## 14. Open Items

- [ ] Run the **Bangla benchmark**: live LLM, grader LLM, embedding model (must run as ONNX on CPU), reranker, STT, TTS.
- [ ] Create the Oracle account with **Singapore or Mumbai** as home region; provision the A1 VM.
- [ ] Buy or obtain a domain; set DNS for `app`, `api`, `livekit`.
- [ ] Confirm current free-tier limits and data-use terms for chosen providers.
- [ ] Tune the answer-cache threshold, reranker skip margin, and exact-vs-HNSW chunk threshold on the test set.
- [ ] Decide email or SSO login for bank staff *(later)*.
