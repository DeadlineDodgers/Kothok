# F4: Answer Engine and Test Chat, Walkthrough

**Version:** 0.2 · **Date:** 2026-12-23 · **Owner:** Samidul Islam (B) · **Status:** Complete

**Design:** [F04-answer-engine.md](../04-design/F04-answer-engine.md) · **Level:** Standard (F4-2 is Deep)

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

The Answer Engine turns a customer's question into a verified, source-linked reply in Bangla, English, or Banglish without ever inventing facts. To stay fast, it runs cache lookup, fact lookup, and hybrid search (meaning + keyword) in parallel, while a background `arq` worker embeds chunks offline.

*Figure 1: How the Answer Engine and background embedding job work.*

```mermaid
flowchart TB
    A[Seed or source chunks] --> B[arq worker embeds offline]
    B --> C[(Postgres pgvector + pg_trgm)]
    D[Customer question] --> E[Parallel cache + fact + hybrid search]
    C --> E
    E --> F[Stream grounded answer or not sure]
```

*Chunks are embedded offline by `worker`, and live questions run parallel lookups before streaming a grounded reply.*

**Planned files**

```
docs/04-design/F04-answer-engine.md             F4 design doc (F4-1)
backend/app/worker.py                           arq WorkerSettings entrypoint (F4-1)
backend/app/modules/answer_engine/jobs.py       embed_chunks_job on seed/workspace chunks (F4-1)
backend/app/modules/answer_engine/retrieval.sql Single-query hybrid search (F4-2)
backend/app/modules/answer_engine/engine.py     Real AnswerEngine replacing stub (F4-3..F4-6)
backend/tests/test_embed_job.py                 Tests embedding job and idempotency (F4-1)
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [F04-answer-engine.md](../04-design/F04-answer-engine.md) | Full F4 design, latency budget, and isolation rules. |
| [ADR-0010](../03-decisions/adr/0010-postgres-pgvector-trgm-exact-search.md) | Explains pgvector + pg_trgm + exact search for small tenants. |
| [ADR-0011](../03-decisions/adr/0011-parallel-answer-engine-cache-fact-lookup.md) | Explains why cache, fact lookup, and search run in parallel. |

## 2. The skeleton

**Run it:** `cd backend && uv run pytest tests/test_embed_job.py -v`

*Figure 2: How `worker.py` runs `embed_chunks_job` on seed chunks.*

```mermaid
sequenceDiagram
    participant W as arq worker.py
    participant J as answer_engine/jobs.py
    participant E as FakeEmbedder
    W->>J: embed_chunks_job(ctx, workspace_id)
    J->>E: embed([chunk.content, ...])
    E-->>J: vectors
    J-->>W: {"embedded": 2, "skipped": 0}
```

**Tour** (in the order the code runs)

1. [backend/app/worker.py](../../backend/app/worker.py): Registers `embed_chunks_job` and `REDIS_URL` in `WorkerSettings`.
2. [backend/app/modules/answer_engine/jobs.py](../../backend/app/modules/answer_engine/jobs.py): Embeds `DEFAULT_SEED_CHUNKS` (or passed chunks) via `Embedder`, skipping chunks that already have embeddings unless `force=True`.
3. [backend/tests/test_embed_job.py](../../backend/tests/test_embed_job.py): Proves embedding and idempotency work without a live model or Redis.

**Still fake:** Uses `FakeEmbedder` and in-memory `DEFAULT_SEED_CHUNKS` dicts until PostgreSQL `chunks` table and `pgvector` hybrid SQL land in `F4-2`.

## 3. Build log

### F4-1: Answer Engine design; embedding job on seed chunks
- **What changed:** Added `F04-answer-engine.md`, `app/worker.py`, `answer_engine/jobs.py` (`embed_chunks_job`), and `tests/test_embed_job.py`.
- **Why this way:** Batch embedding runs in the `arq` `worker` so `api` and `voice-agent` never block the event loop.
- **Rejected:** Embedding inside request handlers.
- **Read this file:** [backend/app/modules/answer_engine/jobs.py](../../backend/app/modules/answer_engine/jobs.py)

### F4-2: Hybrid search in one SQL query
- **What changed:** Added `answer_engine/retrieval.sql` (pgvector cosine + `pg_trgm` `similarity`/`word_similarity` + RRF in one query), `answer_engine/retrieval.py` (`hybrid_search`, `explain_hybrid_search`), and `tests/test_hybrid_search.py`.
- **Why this way:** One SQL round trip filters by `workspace_id`, `review_status = 'approved'`, release window (`release_from` / `release_to`), and `FORCE ROW LEVEL SECURITY` while merging semantic and Bangla/English trigram signals (`ADR-0010`, `ADR-0026`).
- **Rejected:** Two separate DB round trips merged in Python, or PostgreSQL full-text search (no Bangla stemmer).
- **Read this file:** [backend/app/modules/answer_engine/retrieval.sql](../../backend/app/modules/answer_engine/retrieval.sql)

### F4-3: Grounded, streamed answers and the "not sure" path
- **What changed:** Added `answer_engine/prompts/grounded.py` (system prompt + `<context>`/`<question>` tag escaping + localized `NOT_SURE_REPLY_BN`/`EN`), `answer_engine/engine.py` (`GroundedAnswerEngine`, `PostgresRetriever`, chat token & voice sentence streaming, provider-timeout fallback), wired `ws.py` (`get_answer_engine`), and added `tests/test_grounded_answer_engine.py`.
- **Why this way:** Skipping the LLM completely when `hybrid_search` returns no approved chunks prevents hallucination (`FR-4.07`), and wrapping retrieved text in escaped `<context>` blocks separates data from instructions (`FR-4.13`).
- **Rejected:** Letting the LLM answer from general knowledge when retrieval is empty, or building prompts inline inside `ws.py`.
- **Read this file:** [backend/app/modules/answer_engine/engine.py](../../backend/app/modules/answer_engine/engine.py)

### F4-4: Langfuse spans and the first latency baseline
- **What changed:** Added `app/core/tracing.py` (`AnswerTrace`, `LangfuseSink`, `InMemoryTraceSink`), `LANGFUSE_*` settings in `app/core/config.py`, wired `embed`, `retrieve`, `llm_first_token`, and `llm_stream` spans into `GroundedAnswerEngine`, added `tests/test_tracing.py` and `scripts/benchmark_latency.py`, and recorded the first baseline (`own_ms p50=11.32 ms`, `retrieve_ms p50=11.16 ms`).
- **Why this way:** Fire-and-forget ingestion via a shared `httpx.AsyncClient` (`asyncio.create_task`) keeps Langfuse off the critical path, and `structlog` logs every trace locally even when `LANGFUSE_*` keys are unset.
- **Rejected:** Synchronous Langfuse SDK flushes on the hot path (adds latency and failure coupling).
- **Read this file:** [backend/app/core/tracing.py](../../backend/app/core/tracing.py)

### F4-5: Cache and fact lookup, run in parallel with search
- **What changed:** Added `answer_engine/cache.py` (`AnswerCache`, `InMemoryAnswerCache`, `NoOpAnswerCache`, tenant/release-scoped keys, cosine semantic cache, `invalidate_for_fact`), `answer_engine/facts_lookup.py` (`FactLookup`, `InMemoryFactLookup`, Bangla/English/Banglish intent detection, e-commerce product/price-range filter), parallel `asyncio.create_task` execution with task cancellation in `engine.py`, `cache`/`fact_lookup`/`cache_semantic` spans, and `tests/test_cache_and_fact_lookup.py`.
- **Why this way:** Running exact cache, fact lookup, and embed/semantic-cache/retrieval in parallel lets cache and fact hits skip the LLM and cancel slower work (`ADR-0011`), while every entry enforces `workspace_id`, `review_status == "approved"`, release window, and fact invalidation (`FR-4.11`, `ADR-0026`).
- **Rejected:** Sequential cache → fact → search lookup (adds latency on every miss); global cache keys without `workspace_id` and `release_version` (tenant/release leak).
- **Read this file:** [backend/app/modules/answer_engine/engine.py](../../backend/app/modules/answer_engine/engine.py)

### F4-6: Reranker with time limit
- **What changed:** Added `reranker_timeout_ms: int = 120` in `core/config.py`, `answer_engine/rerank.py` (`rerank_chunks`, `is_clear_winner`, hard `asyncio.wait_for` timeout + RRF fallback), wired `rerank` span into `GroundedAnswerEngine` (both chat and voice, skipped on cache/fact hits), and added `tests/test_reranker.py`.
- **Why this way:** Enforcing `asyncio.wait_for` around `reranker.rerank` bounds tail latency for awaitable rerankers (local CPU models must run in `asyncio.to_thread` so they do not block the event loop), while skipping single/clear-winner results saves CPU on obvious matches (`ADR-0012`).
- **Rejected:** Unbounded reranking or skipping reranking in voice without measuring first (`ADR-0012`).
- **Read this file:** [backend/app/modules/answer_engine/rerank.py](../../backend/app/modules/answer_engine/rerank.py)

### F4-7: Test chat page with sources
- **What changed:** Updated `frontend/src/components/ChatPanel.tsx` to store and display deduplicated `sources` from `ChatDone` (with source titles loaded once from `GET /api/v1/sources` when the page opens, links when the source has a URL, `"Unknown source"` for missing IDs, `"No matching sources"` when empty, and a `"Clear chat"` button), added `bn`/`en` keys in `frontend/messages/`, and added tests in `ChatPanel.test.tsx`.
- **Why this way:** Showing sources inline per agent turn lets workspace owners verify grounding (`FR-4.10`) without altering the existing `/api/v1/ws/chat` schema.
- **Rejected:** Looking up source titles again for every answer (extra requests for a list that rarely changes).
- **Read this file:** [frontend/src/components/ChatPanel.tsx](../../frontend/src/components/ChatPanel.tsx)

## 4. Debrief

### What happened

The F4-1 skeleton only embedded two in-memory seed chunks in `jobs.py`. The finished Answer Engine runs real single-query hybrid search in Postgres, a 120 ms timeout-bounded reranker, vertical safety rules in the system prompt, Langfuse tracing, and a test chat UI that resolves source IDs to titles. Cache and fact lookup are built and tested, but switched off in the app (`NoOpAnswerCache` and `NoOpFactLookup`) until Redis, `#84`, and `F3-4`.

```mermaid
flowchart TB
    Q["Customer asks a question"] --> P["Run cache, facts, and search together"]
    P -->|"Cache or fact hit"| S["Stream saved answer"]
    P -->|"Chunks found"| R["Rerank top 10 (120 ms limit)"]
    R --> L["Stream LLM reply with rules"]
    P -->|"No match or no rules"| N["Reply: Not sure + handoff"]
    L --> UI["Test chat shows reply + sources"]
```

*Each question runs cache, fact lookup, and hybrid search in parallel, reranks top hits within 120 ms, and streams a grounded reply with source titles (or "not sure" if ungrounded or missing rules).*

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| Single-query hybrid search (`pgvector` + `pg_trgm` + RRF) | One Postgres round trip with `FORCE ROW LEVEL SECURITY` and Bangla trigram matching (`ADR-0010`) | RRF only reflects rank, so absolute cosine/trigram cutoffs wait on `#63` (`F11`) |
| Parallel cache, fact lookup, and search with `asyncio` cancellation | Cache or fact hits skip embedding, reranking, and LLM calls (`ADR-0011`) | Cache keys still need a vertical-rules hash (`#84`) before enabling production caching |
| Conditional reranker with 120 ms `asyncio.wait_for` timeout | Caps tail latency and falls back to RRF order on timeout or error (`ADR-0012`) | `wait_for` only bounds awaitable/threaded rerankers, not blocking CPU calls on the event loop |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| Agent replies "not sure" even when approved chunks exist | `backend/app/modules/answer_engine/engine.py` (`rules` guard, `DEFAULT_MIN_RRF_SCORE`) and `backend/app/modules/agents/service.py` (`live_agent_policy`) |
| Wrong language or prompt-injection leak | `backend/app/modules/answer_engine/prompts/grounded.py` |
| Hybrid search misses Bangla/English matches or fails RLS | `backend/app/modules/answer_engine/retrieval.sql` and `retrieval.py` |
| High latency or missing Langfuse spans | `backend/app/core/tracing.py` and `backend/scripts/benchmark_latency.py` |
| Reranker timeout or crash breaks/slows answers | `backend/app/modules/answer_engine/rerank.py` |
| Test chat shows "Unknown source" or fails to stream | `frontend/src/components/ChatPanel.tsx` and `backend/app/modules/conversations/ws.py` |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | [F04-answer-engine.md §6–§10](../04-design/F04-answer-engine.md#6-behaviour) | Shows the full hot-path flow, RLS isolation rules, and latency budget | 5 |
| 2 | [engine.py](../../backend/app/modules/answer_engine/engine.py) (`GroundedAnswerEngine.stream_answer`) | Traces parallel tasks, fail-closed `rules` check, rerank, and streaming | 8 |
| 3 | [retrieval.sql](../../backend/app/modules/answer_engine/retrieval.sql) | Shows how `pgvector` cosine, `pg_trgm`, RRF, and `release_version` work in one query | 5 |
| 4 | [rerank.py](../../backend/app/modules/answer_engine/rerank.py) (`rerank_chunks`) | Explains clear-winner skipping, `heading_path` formatting, and timeout/error fallback | 4 |
| 5 | [ChatPanel.tsx](../../frontend/src/components/ChatPanel.tsx) (`ChatPanel`) | Shows WebSocket streaming and one-time `/api/v1/sources` title mapping | 5 |

### Try it yourself

1. In `backend/app/modules/answer_engine/rerank.py`, temporarily change `DEFAULT_CLEAR_WINNER_RATIO = 1.5` to `10.0` so almost no search result is skipped as a clear winner.
2. Run `docker compose run --rm --no-deps backend uv run pytest tests/test_reranker.py -v` and see `test_reranker_skips_when_single_or_clear_winner` fail because the reranker ran instead of skipping.
3. Undo with `git checkout -- backend/app/modules/answer_engine/rerank.py` and re-run the test to see it pass again.

### Worth revisiting

- Why batch chunk embedding runs in the `arq` `worker` instead of `api` (`AGENTS.md` §5.2).
- Why the Answer Engine replies "not sure" + handoff instead of guessing when no approved content matches (`FR-4.07`).
- Why `embed_chunks_job` skips already-embedded chunks when `force=False` (idempotency), and that PostgreSQL `chunks` persistence comes in `F4-2`.
- How parallel exact-cache, fact-lookup, and search tasks cancel slower in-flight tasks on an early hit (`ADR-0011`, `engine.py`).
- How the reranker falls back to RRF search order on a 120 ms timeout or unexpected exception so the customer still gets a grounded answer (`ADR-0012`, `rerank.py`).
