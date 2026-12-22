# F4: Answer Engine and Test Chat, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Status:** Draft

**Design:** [F04-answer-engine.md](../04-design/F04-answer-engine.md) · **Level:** Standard (F4-2 is Deep)

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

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

- Why batch chunk embedding runs in the `arq` `worker` instead of `api` (`AGENTS.md` §5.2).
- Why the Answer Engine replies "not sure" + handoff instead of guessing when no approved content matches (`FR-4.07`).
- Why `embed_chunks_job` skips already-embedded chunks when `force=False` (idempotency), and that PostgreSQL `chunks` persistence comes in `F4-2`.
