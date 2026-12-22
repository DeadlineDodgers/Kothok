# F02: Sources, Ingestion & Vocabulary, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [F02-sources-ingestion.md](../04-design/F02-sources-ingestion.md) · **Level:** Standard · **Issue:** [#23](https://github.com/DeadlineDodgers/Kothok/issues/23) (F2-1: [#24](https://github.com/DeadlineDodgers/Kothok/issues/24))

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Businesses need a safe way to feed their website pages, documents (PDF, DOCX, TXT, Markdown, CSV), manual notes, and Bangla/English vocabulary into Kothok. Feature F2 accepts those inputs, runs crawling and parsing in background workers with strict security checks (SSRF guard, file size/type checks, legacy Bangla font detection), and splits the text into structure-aware chunks ready for fact extraction (F3) and search (F4).

*Figure 1: How data moves through F2.*

```mermaid
flowchart TB
    A[Owner adds URL, file, or note] --> B[API saves source as pending]
    B --> C[File saved to SeaweedFS if upload]
    B --> D[Worker runs ingest job]
    D --> E[Pages saved with hash and Bangla check]
    E --> F[Chunks saved as pending review]
```

*This diagram shows how user inputs are saved immediately by the API and processed asynchronously by background workers into pages and chunks.*

**Planned files**

```
docs/04-design/F02-sources-ingestion.md     Full design doc, API contract, data model, security rules
backend/app/modules/sources/__init__.py     Sources module package
backend/app/modules/sources/schemas.py      Pydantic v2 request/response contracts
backend/app/modules/sources/router.py       HTTP routes under /api/v1/sources and /vocabulary
backend/app/modules/sources/service.py      Business logic (stubbed in F2-1, real in F2-2..F2-5)
backend/app/modules/sources/jobs.py         arq worker job signatures on the ingest queue
backend/tests/test_sources_contract.py      Contract & auth (401) tests for F2-1
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [F02-sources-ingestion.md](../04-design/F02-sources-ingestion.md) | Defines the API contract, 4 tables, crawl limits, and security rules |
| [ADR-0016](../03-decisions/adr/0016-crawler-httpx-trafilatura-playwright.md) | Explains why the crawler tries plain HTTP before Playwright |
| [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Explains `review_status` and knowledge releases (`release_from` / `release_to`) |

## 2. The skeleton

**Run it:** `make lint && make test` (or `make up` and call `POST /api/v1/sources/url` after `POST /api/v1/auth/dev-login`).

*Figure 2: One request through the real files.*

```mermaid
sequenceDiagram
    participant U as User
    participant R as router.py
    participant A as current_user
    participant S as service.py
    U->>R: POST /api/v1/sources/url
    R->>A: check session cookie
    A-->>R: workspace_id
    R->>S: create_url_source(workspace_id, body)
    S-->>R: example SourceRead (pending)
    R-->>U: 201 Created
```

**Actual files added in Stage 2**

```
backend/app/modules/sources/__init__.py    Sources module package
backend/app/modules/sources/schemas.py     Pydantic v2 contracts (SourceRead, VocabularyRead, ...)
backend/app/modules/sources/router.py      /api/v1/sources/* and /api/v1/vocabulary/* routes
backend/app/modules/sources/service.py     Stub handlers returning fixed example data
backend/app/modules/sources/jobs.py        Empty arq job signatures (ingest_file, crawl_site, chunk_source)
backend/app/main.py                        Registers sources_router under /api/v1
backend/tests/test_sources_contract.py     Proves 401 without cookie and contract shapes with cookie
frontend/src/api/schema.d.ts               Regenerated via make api-client
```

**Tour** (in the order the code runs)

1. [backend/app/main.py](../../backend/app/main.py): mounts `sources_router` under `/api/v1`.
2. [backend/app/modules/sources/router.py](../../backend/app/modules/sources/router.py): validates the HTTP input and gets `user.workspace_id` from `current_user`.
3. [backend/app/modules/sources/schemas.py](../../backend/app/modules/sources/schemas.py): defines the exact Pydantic v2 request and response shapes.
4. [backend/app/modules/sources/service.py](../../backend/app/modules/sources/service.py): returns fixed example data (`TODO` comments mark which F2-2..F2-6 task replaces each stub).
5. [backend/app/modules/sources/jobs.py](../../backend/app/modules/sources/jobs.py): holds the empty background job signatures for `F2-3`, `F2-4`, and `F2-5`.

**Still fake:** All `service.py` functions return hardcoded example `SourceRead` / `VocabularyRead` objects and `jobs.py` functions are no-ops; `F2-2` through `F2-6` replace them with real DB, S3, crawler, and chunker logic.

## 3. Build log

### F2-2: Source model, CRUD, statuses, deletion

- **What changed:** Added `Source` SQLAlchemy model (`modules/sources/models.py`), Alembic migration `0002_add_source_table.py` with `enable_rls_sql("source")`, real DB CRUD in `service.py` for URL sources (create, list, get, delete) inside `tenant_session(workspace_id)`, role checks (`owner`/`staff` only, `reviewer` gets `403`), URL `http`/`https` + 2000-char + `extra="forbid"` validation (`422`), and API + two-cookie RLS isolation tests in `tests/test_sources_api.py`.
- **Why this way:** Kept `POST /sources/manual` as a stub because `source_page` (where manual text lives) is added in F2-3; kept `workspace` FK out until F1-3 creates the `workspace` table (`TODO(#33)`).
- **Rejected:** Editing `core/db.py` in this PR to add a shared session-factory dependency (shared `core/` changes should be agreed with Samidul first, so we kept `_session_factory_for_url` local with `TODO(#25)`), adding `source_page`/`knowledge_chunk` early (belongs to F2-3/F2-5), or rejecting deletes on `processing` sources.
- **Read this file:** [backend/alembic/versions/0002_add_source_table.py](../../backend/alembic/versions/0002_add_source_table.py) and [backend/tests/test_sources_api.py](../../backend/tests/test_sources_api.py)
- **Merged `dev` (#51):** Switched `router.py` to `current_workspace_user` / `WorkspaceUser`, re-pointed `0002_add_source_table` to `0002_app_user_session` (single head), and verified `CSRFMiddleware` (`X-CSRF-Token`) in tests.

### F2-3 Slice A: Upload to file storage (S3)

- **What changed:** Added migration `0003_add_source_page_table.py` (the `source_page` table with RLS and FK cascade), the `SourcePage` model, and two small interfaces in `core/`: `storage.py` (`FileStorage` protocol, `S3Storage` for SeaweedFS, `FakeStorage` for tests) and `queue.py` (`JobQueue` protocol, `ArqQueue`, `FakeQueue`). `POST /api/v1/sources/upload` now really works: it checks the file's content (not the browser's `Content-Type` header), rejects files over 20 MB with `413`, stores the file under `{workspace_id}/sources/{source_id}/{safe_filename}`, inserts the `source` row, and queues `ingest_file_job` on the `ingest` queue. `delete_source` now removes the stored file too.
- **Why this way:** The API process only saves the file and returns; the slow parsing happens later in the worker (AGENTS.md rule 5). The `FileStorage` and `JobQueue` interfaces keep the rest of the code independent of SeaweedFS and Redis, so tests use fakes and the provider can change later (NFR-PO-03). The job id is the source id, so the same source can never be queued twice.
- **Rejected:** Reading the whole upload into memory before checking its size (we read it in 1 MB pieces and stop at the limit); trusting the client's `Content-Type` header (a browser can send anything); inserting the row before uploading (an insert failure would leave an orphan file, so we upload first and delete the object if the insert fails).
- **Read this file:** [backend/app/modules/sources/upload.py](../../backend/app/modules/sources/upload.py) — it holds the type and size checks in one readable place.
- **Merged `dev` (#53):** re-pointed `0003_add_source_page_table` to `0003_workspace_membership` (one head), switched write routes to `require_role("owner", "staff")`, and moved the workspace FK TODO to #54. The job is queued by its short arq name `ingest_file_job`.
- **F2-3 Slice B** (parse job and Bangla check) is built in the next PR.

### F2-3 Slice B: Parse job and Bangla check

*Unicode vs legacy Bangla:*

```mermaid
flowchart TB
    A[Extracted text + fonts] --> B{Bijoy font like SutonnyMJ?}
    B -->|Yes| C[is_legacy_bangla = true]
    B -->|No| D{Unicode Bangla + ASCII check}
    D -->|Bijoy ASCII pattern| C
    D -->|Normal Unicode or English| E[is_legacy_bangla = false]
```

- **What changed:** Added `pypdf` (BSD-3) and `python-docx` (MIT) to `pyproject.toml`/`uv.lock`, created `modules/sources/parsers.py` (PDF/DOCX/UTF-8 parsers, NFC normalisation, 5M char cap, 100 MB DOCX zip-bomb guard, empty/scanned check, and legacy Bangla detector), implemented `ingest_file_job` in `modules/sources/jobs.py` (using `asyncio.to_thread` and `tenant_session`), and added `IngestWorkerSettings` (`queue_name = "ingest"`, `max_tries = 3`) in `worker.py`.
- **Why this way:** Separate `IngestWorkerSettings` keeps `WorkerSettings` (`embed_chunks_job`) untouched per ADR-0014. Temporary storage/DB errors raise `Retry` with backoff; permanent errors (corrupt, password-protected, scanned/empty, >5M chars) mark `failed` immediately without wasting retries.
- **Rejected:** PyMuPDF (AGPL-3.0 licence risk); parsing on the event loop (would block arq heartbeats); retrying permanent errors (cannot succeed on retry).
- **Read this file:** [backend/app/modules/sources/parsers.py](../../backend/app/modules/sources/parsers.py) and [backend/app/modules/sources/jobs.py](../../backend/app/modules/sources/jobs.py)

### F2-5: Structure-aware chunker

- **What changed:** Added migration `0004_add_knowledge_chunk_table.py` (with `embedding vector NULL`, B-tree release/source indexes, GIN `gin_trgm_ops` index on `content`, and `enable_rls_sql`), `KnowledgeChunk` model, `modules/sources/chunker.py` (headings/lists/tables/CSV headers, NFC, `MAX_CHUNK_CHARS = 1200`, Bangla `।` sentence breaks that never split inside numbers or `Tk. 60`, `MAX_CHUNKS_PER_SOURCE = 20_000`), wired `ingest_file_job` to parse + chunk + persist atomically in one `tenant_session` transaction, and implemented `chunk_source_job` (registered in `IngestWorkerSettings`) for idempotent re-chunking.
- **Why this way:** Keeping `embedding` as untyped `vector NULL` lets F4's `retrieval.sql` run against `knowledge_chunk` right away while F11-3 picks the model dimension; doing page + chunk replacement in one transaction prevents half-saved pages if chunk insertion fails.
- **Rejected:** Enqueueing a second `chunk_source_job` for every normal upload (extra queue hop and partial-state window); fixed `vector(N)` before F11-3.
- **Read this file:** [backend/app/modules/sources/chunker.py](../../backend/app/modules/sources/chunker.py) and [backend/alembic/versions/0004_add_knowledge_chunk_table.py](../../backend/alembic/versions/0004_add_knowledge_chunk_table.py)

### F2-6 Slice 1: Manual notes and vocabulary (server)

*What happens to a typed note:*

```mermaid
flowchart TB
    A[Owner types a note] --> B[API saves the source and its text]
    B --> C[Job is put in the queue]
    C --> D[Worker splits the text into chunks]
    D --> E[Chunks wait for review]
```

*The API answers right away, and the worker does the slow part later.*

- **What changed:** `POST /sources/manual` and the three `/vocabulary` routes really save now. Migration `0006` adds the `vocabulary_term` table with RLS.
- **Why this way:** A note uses the same tables and the same chunking job as an uploaded file, so review (F3) and search (F4) need no special case for it. The database itself stops the same term from being saved twice, even when two people add it at once.
- **The title is copied into every chunk:** A note called "Delivery charge inside Dhaka" may only say "60 taka". Without the title, search cannot find it and nobody knows what costs 60 taka.
- **Rejected:** Checking for a duplicate term with a query first (two requests at the same moment would both pass); chunking the note inside the API request (AGENTS.md rule 5).
- **Not built yet:** The Sources page (slice 2). Vocabulary is saved, but search and voice do not use it yet.
- **Read this file:** [service.py](../../backend/app/modules/sources/service.py), functions `create_manual_source` and `create_vocabulary_term`

### F2-6 Slice 2: Sources page and worker

*What the owner sees after saving a note:*

```mermaid
flowchart TB
    A[Owner saves a note] --> B[List shows: Waiting]
    B --> C[Worker reads the note]
    B --> D[Page asks again every 3 seconds]
    C --> E[List shows: Done]
    D --> E
```

*The worker does the job, and the page keeps asking until nothing is waiting.*

- **What changed:** The "Sources" menu opens a page to upload files, write notes, and add special words, in Bangla and English. `make up` now starts a `worker`; before, nothing read the queue on a laptop, so sources stayed "Waiting" forever.
- **Why this way:** Asking every 3 seconds is simple and stops when all sources are finished. If a note fails, its text stays in the form, so nobody types it twice.
- **Fixed after review:** The page now waits for each answer before it asks again. With a fixed 3-second timer, a slow connection never showed the new status, because every newer question cancelled the older answer.
- **Rejected:** A WebSocket for the status (more code for a page that is open for a minute); a website link form now (without the crawler it would wait forever).
- **Not built yet:** Website links (F2-4), and the warning for old Bangla fonts. The reason for a failed source is in English only.
- **Read this file:** [SourcesManager.tsx](../../frontend/src/components/SourcesManager.tsx)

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

- Why `router.py` ignores `workspace_id` in request bodies and reads `user.workspace_id` only from `current_user` (the signed `kothok_session` cookie)
- Why missing or invalid `kothok_session` cookies return `401 Unauthorized` on every `/sources/*` and `/vocabulary/*` route
- Why Workspace Y gets `404 Not Found` for Workspace X's source ID (RLS filters by `app.workspace_id`, so Postgres returns no row)
- Why Alembic uses `DATABASE_ADMIN_URL` (`admin` owns tables) while `service.py` uses `DATABASE_URL` (`app` has `NOBYPASSRLS` so RLS is enforced on every query)
