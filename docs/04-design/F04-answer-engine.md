# F4: Answer Engine and Test Chat, Design

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Samidul Islam (B) · **Reviewers:** Md Hasan Jamil (A), Muhammad Rahatul Islam (C) · **Status:** Draft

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

`AnswerEngine.stream_answer(request: AnswerRequest) -> AsyncIterator[AnswerChunk]` is an internal Python service interface (called in-process by `conversations/ws.py` and `voice.py`).

| Method / Channel | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| WS | `/api/v1/ws/chat` | `ChatQuestion` (`text`) | Stream of `ChatDelta`, `ChatDone(sources)`, `ChatError` | Session cookie (dashboard) or widget token (`F8`) |
| POST | `/api/v1/workspaces/{id}/jobs/embed-seed` | — | `{"job_id": "..."}` (`202`) | `owner`, `staff` (F4-1 dev/seed trigger) |

## 5. Data model changes

```mermaid
erDiagram
    WORKSPACE ||--o{ CHUNK : has
    WORKSPACE ||--o{ ANSWER_CACHE : has
    AGENT_VERSION ||--o{ CHUNK : release_range
    ANSWER_CACHE }o--o{ FACT : invalidates_on_change
```

- **`chunks`** *(owned jointly with F2; F4-1 adds `embedding vector(...)` + `pg_trgm` GIN index if not yet created)*: `id`, `workspace_id`, `source_id`, `content`, `embedding`, `review_status`, `valid_from_release`, `valid_to_release`.
- **`answer_cache`** *(F4-5)*: `id`, `workspace_id`, `question_hash`, `question_embedding`, `answer_text`, `sources`, `linked_fact_ids`, `valid_from_release`, `valid_to_release`.
- **`workspace_id` + RLS policy:** `FORCE ROW LEVEL SECURITY` on `chunks` and `answer_cache`, filtering by `workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid`.
- **Indexes:** B-tree `(workspace_id, valid_from_release, valid_to_release)`, GIN trigram on `content` (`gin_trgm_ops`), HNSW on `embedding` for large tenants (exact search for `< ~20k` chunks per ADR-0010).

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
- **Background (`worker` via `arq`):** `embed_chunks_job(ctx, workspace_id, chunk_ids)` embeds chunks in batches using `Embedder` provider (`FakeEmbedder` until `F11-4`) and updates `chunks.embedding` inside `tenant_session(workspace_id)`. Idempotent: skips chunks already embedded unless `force=True`.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| `pgvector` or `reranker` exceeds timeout (`120 ms`) | Reranker skips and falls back to RRF order (`ADR-0012`) |
| LLM provider fails or times out | Try fallback provider (`NFR-R-01`), else send "not sure + handoff" |
| Retrieved text contains prompt injection | Wrapped in `<context>` data blocks with explicit system instruction (`FR-4.13`) |
| Workspace has `< 20k` chunks | Use exact cosine distance over workspace rows for 100% recall (`ADR-0010`) |

## 9. Security and tenant isolation

- Every SQL query in `retrieval.sql`, `facts_lookup.py`, and `cache.py` runs inside `tenant_session(workspace_id)` (`FORCE ROW LEVEL SECURITY`) and filters by `review_status = 'approved'` and the agent version's knowledge release (`ADR-0026`).
- Redis cache keys include `{workspace_id}:{release_id}:{question_hash}` so tenants and releases never collide.
- Isolation tests verify Workspace A never retrieves Workspace B's chunks, facts, or cached answers.

## 10. Latency impact

**This is the hot path.** Budget (`architecture.md` §8): Answer Engine own work `<= 60 ms` p50 (`NFR-P-03`), first chat token `<= 1.0 s` p50 (`NFR-P-02`). `F4-4` adds Langfuse spans around embed, cache, retrieval, rerank, and LLM first token before `F4-5`/`F4-6` optimizations.

## 11. Dependencies and stubs

- **Depends on:** `F0-10` (done), `Embedder`/`Reranker`/`LLM` interfaces (`F0-7`), `chunks` schema (`F2-5` / seed chunks for `F4-1`), `facts` (`F3-4` / seed facts for `F4-5`).
- **Stub/seed data:** `F4-1` uses a seed chunk fixture + `FakeEmbedder` so `F4-2` can benchmark hybrid SQL before `F2-5` lands.
- **Provides to others:** `AnswerEngine.stream_answer()` for `F8` (widget), `F9` (voice), `F6` (verification), `F10` (conversations).

## 12. Test plan

| Level | What |
|---|---|
| Unit | Embedding job idempotency, prompt builder (`FR-4.13`), reranker skip/timeout logic, cache key/invalidation |
| API | WebSocket streaming with sources (`FR-4.10`), "not sure" fallback (`FR-4.07`), `embed-seed` job enqueue |
| Isolation | Workspace A cannot retrieve Workspace B's chunks or cached answers; unapproved/out-of-release chunks excluded |
| Verification scenarios | Known fact, missing fact, Bangla/English/Banglish, prompt injection |

## 13. Open questions

- [ ] Confirm exact vector dimension (`384` vs `768` vs `1024`) after `F11-3` benchmark picks the ONNX embedding model.
