# F4: Answer Engine and Test Chat, Design

**Version:** 0.2 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Reviewers:** Md Hasan Jamil (A), Muhammad Rahatul Islam (C) · **Status:** In review

## 1. Summary

The Answer Engine takes a customer question (from chat WebSocket or voice-agent), searches only the workspace's approved knowledge for the active agent version, and streams a grounded reply with sources—or replies "not sure" and offers a handoff. To keep latency low (`NFR-P-02`, `NFR-P-03`), cache lookup, fact lookup, and hybrid retrieval (`pgvector` + `pg_trgm` + RRF) run in parallel.

## 2. Requirements covered

| ID | Requirement (short) |
|---|---|
| FR-4.01 | Answer using only approved content of the workspace |
| FR-4.02 | Return pre-verified cached answer above similarity threshold |
| FR-4.03 | Answer structured questions from approved facts on intent match |
| FR-4.04 | Hybrid search: semantic (`pgvector`) + keyword (`pg_trgm`) merged via RRF |
| FR-4.05 | Rerank within configurable timeout; skip if clear winner or timeout |
| FR-4.06 | Stream answers token by token (chat) and sentence by sentence (voice) |
| FR-4.07 | Reply "not sure" + offer handoff when no approved content answers |
| FR-4.08 | Record unanswered questions *(persisted when F10-1 lands)* |
| FR-4.09 | Reply in customer's language (Bangla, English, or mixed) |
| FR-4.10 | Show sources used for each answer in test chat |
| FR-4.11 | Never serve cached answer linked to a changed fact in a new version |
| FR-4.12 | Never claim an action is complete unless a real integration confirmed it |
| FR-4.13 | Treat retrieved/crawled text as quoted data, never instructions |
| NFR-P-02 | First chat token within 1.0 s (p50) |
| NFR-P-03 | Answer Engine own processing ≤ 60 ms (p50), excluding model calls |
| NFR-P-04 | Cache/fact-lookup answers start within 0.8 s (p50) in voice |
| NFR-L-01 | Understand Bangla script, English, and Banglish |

**Out of scope:** Document crawling/chunking (`F2`), fact extraction/approval UI (`F3`), full conversation/handoff persistence (`F10`), and live external order/bank API actions.

## 3. User flow

1. Owner/staff opens `/dashboard/chat` (test chat) or a customer uses the widget.
2. User sends a question in Bangla, English, or Banglish.
3. Answer Engine runs cache, fact lookup, and hybrid retrieval in parallel.
4. Reply streams token by token onto the screen with source links (`FR-4.10`); if nothing approved matches, the agent says it is not sure and offers a handoff (`FR-4.07`).

## 4. API contract

`AnswerEngine.stream_answer(request: AnswerRequest) -> AsyncIterator[AnswerChunk]` is an internal Python service interface (called in-process by `conversations/ws.py` and `voice.py`). `AnswerRequest` carries the workspace's active vertical `rules` (`FR-5.06`); if `rules` is empty, `GroundedAnswerEngine` logs an error and returns the `"not sure"` reply.

| Method / Channel | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| WS | `/api/v1/ws/chat` | `ChatQuestion` (`text`) | Stream of `ChatDelta`, `ChatDone(sources)`, `ChatError` | Session cookie (dashboard) or widget token (`F8`) |
| POST | `/api/v1/workspaces/{id}/jobs/embed-seed` | — | `{"job_id": "..."}` (`202`) | `owner`, `staff` (`{id}` verified against session membership & role per `FR-1.06`) |

## 5. Data model changes

```mermaid
erDiagram
    WORKSPACE ||--o{ KNOWLEDGE_CHUNK : has
    WORKSPACE ||--o{ ANSWER_CACHE : has
    WORKSPACE ||--o{ KNOWLEDGE_RELEASE : has
    KNOWLEDGE_RELEASE ||--o{ AGENT_VERSION : pins
    ANSWER_CACHE }o--o{ FACT : invalidates_on_change
```

- **`knowledge_chunk`** *(created by **F2-5**)*: `id`, `workspace_id`, `source_id`, `source_page_id`, `content`, `heading_path`, `review_status`, `release_from`, `release_to`.
- **F4 migration (after `F11-3` picks the embedding model and dimension `N`):** F4 adds `embedding vector(N)` plus the HNSW and `pg_trgm` GIN indexes on `knowledge_chunk` in its own migration. Until `F2-5` and `F11-3` land, `F4-1` and `F4-2` use the seed fixture.
- **`answer_cache`** *(F4-5)*: `id`, `workspace_id`, `question_hash`, `question_embedding`, `answer_text`, `sources`, `linked_fact_ids`, `release_from`, `release_to`. *(TODO(#84): before enabling production caching, include a vertical-rules hash in cache keys or invalidate when vertical rules change, because a new agent version can keep the same `release_version`.)*
- **`workspace_id` + RLS policy:** `FORCE ROW LEVEL SECURITY` on `knowledge_chunk` and `answer_cache`, filtering by `workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid`.
- **Indexes:** B-tree `(workspace_id, release_from, release_to)`, GIN trigram on `content` (`gin_trgm_ops`), HNSW on `embedding` for large tenants (exact search for `< ~20k` chunks per ADR-0010).

## 6. Behaviour

```mermaid
flowchart TB
    Q[Question] --> X[Redis exact cache]
    Q --> M[Local ONNX embed]
    Q --> K[Approved fact lookup]
    M --> SC[Semantic cache]
    M --> H[Hybrid SQL: vector + trgm + RRF]
    X & SC & K --> W{Cache or fact hit?}
    W -->|yes| ANS[Stream cached/fact answer]
    H --> R[Rerank with 120ms timeout]
    R --> G{Grounded?}
    G -->|yes| L[Stream LLM with quoted context] --> ANS
    G -->|no| NS[Not sure + handoff]
```

## 7. Jobs and processes

- **Hot path (`api` and `voice-agent`):** `AnswerEngine.stream_answer()` runs in-process with shared `asyncpg` pool, `Redis`, and `httpx.AsyncClient`. Never parses files or batch-embeds on the hot path.
- **Background (`worker` via `arq`):** `embed_chunks_job(ctx, workspace_id: uuid.UUID, ...)` embeds chunks in batches using `Embedder` provider (`FakeEmbedder` until `F11-4`) and updates `knowledge_chunk.embedding` inside `tenant_session(workspace_id)`. Idempotent: skips chunks already embedded unless `force=True`.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| `pgvector` or `reranker` exceeds timeout (`120 ms`) | Reranker skips and falls back to RRF order (`ADR-0012`) |
| LLM provider fails or times out | Try fallback provider (`NFR-R-01`), else send "not sure + handoff" |
| Retrieved text contains prompt injection | Wrapped in `<context>` data blocks with explicit system instruction (`FR-4.13`) |
| Workspace has `< 20k` chunks | Use exact cosine distance over workspace rows for 100% recall (`ADR-0010`) |

## 9. Security and tenant isolation

- `POST /api/v1/workspaces/{id}/jobs/embed-seed` checks `{id}` against the caller's session membership and role (`FR-1.06`) via `require_role("staff")`; `{id}` is never trusted alone.
- Every SQL query in `retrieval.sql`, `facts_lookup.py`, and `cache.py` runs inside `tenant_session(workspace_id)` (`FORCE ROW LEVEL SECURITY`) and filters by `review_status = 'approved'` and the agent version's `knowledge_release` (`release_from` / `release_to`, `ADR-0026`).
- Redis cache keys include `{workspace_id}:{release_id}:{question_hash}` so tenants and releases never collide.
- Isolation tests verify Workspace A never retrieves Workspace B's `knowledge_chunk`, facts, or `answer_cache` entries.

## 10. Latency impact

**This is the hot path.** Budget (`architecture.md` §8): Answer Engine own work `<= 60 ms` p50 (`NFR-P-03`), first chat token `<= 1.0 s` p50 (`NFR-P-02`). `F4-4` adds Langfuse spans around embed, cache, retrieval, rerank, and LLM first token before `F4-5`/`F4-6` optimizations.

**First latency baseline (`F4-4`, `backend/scripts/benchmark_latency.py`, n=25 against live PostgreSQL + `FakeEmbedder`/`FakeLLM`):**
- `retrieve_ms`: `p50=11.16 ms`, `p95=15.30 ms`
- `own_ms` (excluding model calls): `p50=11.32 ms`, `p95=15.46 ms` (within `<= 60 ms` `NFR-P-03` budget)
- `total_ms`: `p50=11.71 ms`, `p95=15.55 ms`

## 11. Dependencies and stubs

- **Depends on:** `F0-10` (done), `Embedder`/`Reranker`/`LLM` interfaces (`F0-7`), `knowledge_chunk` table (`F2-5`, done), `facts` (`F3` — `InMemoryFactLookup` used until `F3` lands).
- **Stub/seed data:** Uses `FakeEmbedder`/`FakeLLM`/`FakeReranker` until `F11-3`/`F11-4`. `InMemoryAnswerCache` and `InMemoryFactLookup` are built and tested, but switched off in the app (`NoOpAnswerCache` and `NoOpFactLookup`) until Redis, `#84`, and `F3-4`.
- **Provides to others:** `AnswerEngine.stream_answer()` for `F8` (widget), `F9` (voice), `F6` (verification), `F10` (conversations).

## 12. Test plan

| Level | What |
|---|---|
| Unit | Embedding job idempotency, prompt builder (`FR-4.13`), reranker skip/timeout logic, cache key/invalidation |
| API | WebSocket streaming with sources (`FR-4.10`), "not sure" fallback (`FR-4.07`), `embed-seed` job enqueue + role check |
| Isolation | Workspace A cannot retrieve Workspace B's `knowledge_chunk` or `answer_cache`; unapproved/out-of-release chunks excluded |
| Verification scenarios | Known fact, missing fact, Bangla/English/Banglish, prompt injection |

## 13. Open questions

- [ ] Confirm exact vector dimension `N` (`384` vs `768` vs `1024`) after `F11-3` benchmark picks the ONNX embedding model.
- [ ] Accept `ADR-0014` (`arq`) and `ADR-0026` (versioned approved knowledge) with the team this week.
