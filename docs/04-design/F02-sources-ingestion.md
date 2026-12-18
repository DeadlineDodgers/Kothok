# F2: Sources, Ingestion & Vocabulary, Design

**Version:** 0.1 · **Date:** 2026-12-18 · **Owner:** Md Hasan Jamil · **Reviewers:** Samidul Islam, Muhammad Rahatul Islam · **Status:** Draft

Depends on [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) (pending acceptance).

## 1. Summary

Feature F2 lets workspace owners and staff add knowledge sources—website URLs, uploaded documents, or manual notes—along with custom Bangla/English vocabulary terms. Background workers safely crawl or parse the content, check for legacy non-Unicode Bangla fonts, and split the text into structure-aware chunks ready for fact extraction (F3) and search (F4).

## 2. Requirements covered

| ID | Requirement (short) |
|---|---|
| FR-2.01 | Add a website URL as a source |
| FR-2.02 | Crawl same domain only, respect `robots.txt`, stop at page and depth limits |
| FR-2.03 | Fetch with plain HTTP first; use headless browser only when main content is too small |
| FR-2.04 | Accept uploaded PDF, DOCX, TXT, Markdown, and CSV files up to 20 MB each |
| FR-2.05 | Extract Bangla text as Unicode and warn on non-Unicode (legacy) Bangla fonts |
| FR-2.06 | Let owners and staff enter facts and notes manually |
| FR-2.07 | Add vocabulary terms with spelling variants and pronunciation |
| FR-2.08 | Show each source's status (`pending`, `processing`, `done`, `failed`) and failure reason |
| FR-2.09 | Store a content hash for every crawled page |
| FR-2.10 | Split content into structure-aware chunks and record each chunk's source |
| FR-2.11 | Delete a source's chunks, facts, and files when the source is deleted |
| NFR-P-06 | Speed target: ingest a 100-page website within 10 minutes |
| NFR-S-04 | Crawler refuses private, loopback, link-local, and cloud-metadata IPs (including redirects) |
| NFR-S-07 | Check uploaded file type/size; store outside web root; serve via short-lived signed URLs |
| NFR-PO-03 | Use the S3 API for file storage |
| NFR-L-02 | Store and display Bangla text as Unicode without corruption |
| UI-05 | Show progress and final status for long-running ingestion jobs |

**Out of scope:** Structured fact extraction and approval workflows (F3), vector embeddings (F4-1 adds `embedding` to `knowledge_chunk` after F11-3 picks the model), and scheduled re-crawling / change diffs (F12).

## 3. User flow

1. An owner or staff member opens the **Sources** page (`/[locale]/(dashboard)/sources`) in Bangla or English.
2. They add a source by:
   - pasting a website URL (`POST /api/v1/sources/url`),
   - uploading a PDF, DOCX, TXT, Markdown, or CSV file up to 20 MB (`POST /api/v1/sources/upload`), or
   - typing a manual note (`POST /api/v1/sources/manual`).
3. The source appears immediately with status `pending`, then updates to `processing` while the worker crawls/parses and chunks it, and finally `done` (or `failed` with a plain-language reason).
4. If a file or page uses legacy non-Unicode Bangla fonts (such as Bijoy ANSI), the dashboard flags it with a warning so the user can upload a Unicode version.
5. On the **Vocabulary** section of the page, they add domain terms, spelling variants, and pronunciation hints (`POST /api/v1/vocabulary`).
6. Deleting a source (`DELETE /api/v1/sources/{id}`) removes its S3 file, pages, chunks, and (once F3 exists) linked facts.

## 4. API contract

All routes live under `/api/v1`, require a signed-in user (`current_user`), and take `workspace_id` **only** from the authenticated session—never from the request body.

| Method | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| POST | `/api/v1/sources/url` | `SourceUrlCreate` (`url`, optional `title`) | `SourceRead` (`201`) | owner, staff |
| POST | `/api/v1/sources/upload` | Multipart `file` (≤ 20 MB), optional `title` | `SourceRead` (`201`) | owner, staff |
| POST | `/api/v1/sources/manual` | `SourceManualCreate` (`title`, `content`) | `SourceRead` (`201`) | owner, staff |
| GET | `/api/v1/sources` | Query: optional `status`, `kind` | `SourceListResponse` (`200`) | owner, staff, reviewer |
| GET | `/api/v1/sources/{id}` | Path: `id` (`UUID`) | `SourceRead` (`200`) | owner, staff, reviewer |
| DELETE | `/api/v1/sources/{id}` | Path: `id` (`UUID`) | `204 No Content` | owner, staff |
| GET | `/api/v1/vocabulary` | — | `VocabularyListResponse` (`200`) | owner, staff, reviewer |
| POST | `/api/v1/vocabulary` | `VocabularyCreate` (`term`, `variants`, `pronunciation`) | `VocabularyRead` (`201`) | owner, staff |
| DELETE | `/api/v1/vocabulary/{id}` | Path: `id` (`UUID`) | `204 No Content` | owner, staff |

**Manual notes (`POST /api/v1/sources/manual`):** Stored as a `source` with `kind = "manual"`. Its text is stored in `source_page` and split into `knowledge_chunk` rows (with `review_status = "pending"`). Structured key-value facts and approvals remain in F3.

**Error codes:** `400` (unsupported file type or invalid URL), `401` (not signed in), `403` (insufficient role), `404` (source or term not found in this workspace), `413` (file exceeds 20 MB), `422` (validation error, or URL blocked by SSRF guard).

## 5. Data model changes

Every table includes `workspace_id UUID NOT NULL`, a `(workspace_id, ...)` index, UUIDv7 primary keys, UTC timestamps, and Row-Level Security via `enable_rls_sql` (implemented in F2-2).

*Figure 1: Entity-relationship diagram for F2 tables.*

```mermaid
erDiagram
    SOURCE ||--o{ SOURCE_PAGE : contains
    SOURCE ||--o{ KNOWLEDGE_CHUNK : produces
    SOURCE_PAGE ||--o{ KNOWLEDGE_CHUNK : splits_into
    VOCABULARY_TERM }o--|| WORKSPACE : belongs_to
```

*Each source belongs to a workspace, holds one or more parsed/crawled pages, and produces structure-aware chunks; vocabulary terms belong directly to the workspace.*

- **`source`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL), `kind` (`url | file | manual`), `title` (TEXT), `url` (TEXT nullable), `s3_key` (TEXT nullable), `status` (`pending | processing | done | failed`), `error_reason` (TEXT nullable), `page_count` (INT default 0), `created_at` (TIMESTAMPTZ), `updated_at` (TIMESTAMPTZ). Index: `(workspace_id, status, created_at)`. *(Implemented in F2-2 via `0002_add_source_table.py` and `modules/sources/models.py`, without FK to `workspace` until F1-3.)*
- **`source_page`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL), `source_id` (FK → `source.id` ON DELETE CASCADE), `url` (TEXT nullable), `content_hash` (TEXT, SHA-256 for FR-2.09), `title` (TEXT nullable), `raw_text` (TEXT), `is_legacy_bangla` (BOOLEAN default false, FR-2.05), `created_at` (TIMESTAMPTZ). Index: `(workspace_id, source_id)`. *(Implemented in F2-3 via `0003_add_source_page_table.py` and `modules/sources/models.py`.)*
- **`knowledge_chunk`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL), `source_id` (FK → `source.id` ON DELETE CASCADE), `source_page_id` (FK → `source_page.id` ON DELETE CASCADE), `content` (TEXT), `heading_path` (TEXT nullable), `review_status` (TEXT default `'pending'`, exact name from ADR-0026; F2 always writes `pending`), `release_from` (INT nullable, empty in F2; set by F3-6), `release_to` (INT nullable, empty in F2; set by F3-6), `created_at` (TIMESTAMPTZ). Index: `(workspace_id, source_id)`, `(workspace_id, review_status)`.
  - *Note:* Do **not** add the `embedding` column in F2. Its vector dimension depends on the model chosen in F11-3. **F4-1 adds `embedding` after F11-3.**
- **`vocabulary_term`**: `id` (UUIDv7 PK), `workspace_id` (UUID NOT NULL), `term` (TEXT), `variants` (TEXT[] / JSONB list of strings), `pronunciation` (TEXT nullable), `created_at` (TIMESTAMPTZ). Index: `(workspace_id, term)`.
- **Migration name:** `0002_add_source_table.py` (F2-2: `source` table + RLS). `source_page`, `knowledge_chunk`, and `vocabulary_term` tables are added in F2-3, F2-5, and F2-6.

## 6. Behaviour

*Figure 2: How a source flows from user upload/URL to chunks.*

```mermaid
flowchart TB
    A[User adds URL, file, or note] --> B[API saves source as pending]
    B --> C[File saved to SeaweedFS if upload]
    B --> D[Worker runs ingest job]
    D --> E[Pages saved with hash and Bangla check]
    E --> F[Chunks saved as pending review]
```

*The API validates and records the source immediately, then hands off crawling, parsing, and chunking to background worker jobs.*

### Source status lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> processing : worker starts
    processing --> done : chunks saved
    processing --> failed : error_reason saved
```

### Decisions made in this design

1. **Default crawl limits (TBD-4, Owner: Md Hasan Jamil):** Default **100 pages max, depth 3**, same domain only, respecting `robots.txt` (`FR-2.02`). Note that `NFR-P-06` (100 pages in 10 minutes) is a speed target, not the limit. *Alternative rejected:* unlimited crawling (risks runaway jobs and memory spikes on the VPS).
2. **Worker job retry count:** **3 retries** with exponential backoff (matching `NFR-R-02` and `architecture.md` §6.8). *Alternative rejected:* 1 retry (too brittle for transient network timeouts) or unlimited retries (blocks the `ingest` queue).

## 7. Jobs and processes

- **`api` process:** Validates requests, checks file type/size, uploads raw files to SeaweedFS (`NFR-PO-03`), inserts `source` (`pending`), enqueues an `arq` job on the `ingest` queue, and returns `SourceRead` immediately (never blocks the event loop).
- **`worker` process (`ingest` queue):**
  - `ingest_file_job(workspace_id, source_id)` — downloads from SeaweedFS, parses PDF/DOCX/TXT/MD/CSV, runs Bangla Unicode/legacy-font check, saves `source_page`, then triggers chunking.
  - `crawl_site_job(workspace_id, source_id)` — checks `robots.txt`, crawls same-domain pages up to 100 pages / depth 3 using `httpx` + `trafilatura` first and Playwright fallback only when main content is too small (`FR-2.03`), computes SHA-256 `content_hash`, saves `source_page`, then triggers chunking.
  - `chunk_source_job(workspace_id, source_id)` — splits `source_page` text along headings, FAQ items, and CSV/product rows into `knowledge_chunk` rows (`review_status = "pending"`), then marks `source.status = "done"`.
- **Idempotency:** Each job deletes any partial `source_page` / `knowledge_chunk` rows for that `source_id` before writing, so retrying up to 3 times never creates duplicates.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| File > 20 MB or unsupported extension/MIME | Rejected at API with `413` / `400` before touching S3 |
| URL resolves to private/loopback/metadata IP (or redirects to one) | Blocked by SSRF guard; source marked `failed` with reason (`NFR-S-04`) |
| Legacy non-Unicode Bangla font (e.g., Bijoy) detected | `source_page.is_legacy_bangla = true`; UI shows warning (`FR-2.05`) |
| Empty page or unreadable/corrupt PDF | Source marked `failed` with clear `error_reason` (`FR-2.08`) |
| Source deleted while `processing` | Cascade delete removes rows; worker checks source existence before committing (`FR-2.11`) |

## 9. Security and tenant isolation

- **SSRF guard (`NFR-S-04`):** Before every HTTP request and after every redirect, resolve DNS and reject `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16` (cloud metadata), and IPv6 equivalents (`::1`, `fc00::/7`, `fe80::/10`).
- **File storage (`NFR-S-07`, `ADR-0017`):** Files are stored in SeaweedFS under `{workspace_id}/sources/{source_id}/{filename}`, never served directly from disk; any download uses short-lived signed S3 URLs.
- **Untrusted content:** Crawled/parsed text is stored as data only; prompt-injection wrapping happens in the Answer Engine (`F4`).
- **Isolation:** Every table has `workspace_id` + `FORCE ROW LEVEL SECURITY`; every endpoint and worker job runs inside `tenant_session(workspace_id)`.

## 10. Latency impact

Does **not** touch the chat/voice hot path directly. Ingestion runs asynchronously in `worker` (`ingest` queue). On the hot path (`F4`), `knowledge_chunk` is queried once with `(workspace_id, review_status, release_from, release_to)` indexes.

## 11. Dependencies and stubs

- **Depends on:** `F0-10` (thin slice), `F1-2`/`F1-3` (real `current_user` & roles; uses `F0-9` dev-login stub until then), `ADR-0026` (pending acceptance).
- **Provides to others:** `SourceRead`, `KnowledgeChunk` schema contract for `F3` (fact extraction) and `F4` (hybrid search).

## 12. Test plan

| Level | What |
|---|---|
| Unit | File size/type validation, SSRF IP blocker, Bangla legacy-font detector, structure-aware chunker |
| API | All `/sources/*` and `/vocabulary/*` routes: happy path, `401` unauthenticated, `400`/`413` invalid uploads, cascade delete |
| Isolation | Workspace A cannot read or delete Workspace B's `source`, `source_page`, `knowledge_chunk`, or `vocabulary_term` |
| Verification scenarios | Crawled/uploaded text becomes traceable `knowledge_chunk` rows; `localhost` URLs refused |
| Frontend / E2E | Upload/URL form shows `pending` → `done`/`failed` status; vocabulary CRUD works in `bn` and `en` |

## 13. F2-3 implementation notes

**Built in Slice A (upload and storage).** `POST /api/v1/sources/upload` accepts PDF, DOCX, TXT, Markdown, and CSV up to 20 MB, stores the file in SeaweedFS, inserts the `source` row, and queues `ingest_file_job`. `source_page` was created by migration `0003_add_source_page_table.py`.

**Planned for Slice B (parse job and Bangla check).** `ingest_file_job` will download the file, parse it, and write `source_page` rows with `content_hash` (SHA-256) and `is_legacy_bangla`. Text will be stored NFC-normalised (NFR-L-02).

**Job name and queue.** The API queues the job by its short arq name `ingest_file_job` on the `ingest` queue, with the source id as the job id. Slice B must register `ingest_file_job` in `WorkerSettings.functions` and set `queue_name = "ingest"`; otherwise queued jobs never run.

### 13.1 Libraries and licences

| Library | Licence | Why this one |
|---|---|---|
| `aioboto3` | Apache-2.0 | Async S3 client; matches the async code style and never blocks the event loop (AGENTS.md rule 5) |
| `pypdf` | BSD-3-Clause | Pure-Python PDF text extraction; no compiled parts, so the image stays simple |
| `python-docx` | MIT | Reads DOCX paragraphs and tables |

**Rejected: PyMuPDF (AGPL-3.0).** PyMuPDF extracts PDF text faster and better than `pypdf`, but its AGPL licence would require our whole project to be AGPL. `pypdf` gives us permissive terms for the same feature. `pdfplumber` (MIT) was also considered and rejected for now: it pulls in a PDF renderer and adds about 55 MB, which we can add later if `pypdf` cannot read a real customer's document.

### 13.2 File type and size checks (FR-2.04, NFR-S-07)

The client's `Content-Type` header is **ignored** — only the bytes decide. A file is accepted when its extension and its content agree:

| Extension | Content check |
|---|---|
| `.pdf` | starts with `%PDF` |
| `.docx` | a zip archive containing `word/document.xml` |
| `.txt`, `.md`, `.markdown`, `.csv` | decodes as UTF-8 (incremental decoder over the whole file) |

Wrong type → `400`. Over 20 MB → `413`. The upload is read in 1 MB pieces and the reader stops as soon as the limit is passed, so a large upload is never held whole in memory.

### 13.3 Legacy Bangla detection (FR-2.05)

`is_legacy_bangla` marks a page whose Bangla text uses an **old, non-Unicode font** (Bijoy and its family). Two checks, in order:

1. **Font names.** The PDF's `/BaseFont` entries or the DOCX run fonts are inspected for known legacy fonts — `SutonnyMJ`, and any font whose name ends in `MJ` (the Bijoy convention: SutonnyMJ, SolaimanMJ,-calibri-free variants such as `NirmalaUI` are Unicode and are not matched).
2. **Letter ratio (backup).** If the font names are unavailable, the text itself is measured: the page is flagged when it has almost no Bangla letters (fewer than 1 % of letters fall in the Bangla block `U+0980`–`U+09FF`) **and** it shows Bijoy-style ASCII patterns (many of `i`/`I`, `n`/`N`, `u`/`U` followed by `c`, `v`/`V`, `b`/`B` followed by `h`, often mixed with stray `Á` `Ë` `Ì` `Ñ` `Ò` `×`).

**Limits of this rule — it is a warning, not a proof.** It can miss a legacy document whose glyphs were already mapped back to Unicode, and it can flag an English document that happens to contain those letters. The owner sees a warning that the document may not display correctly and is asked to upload a Unicode version; the document is never blocked or silently changed.

## 14. Open questions

- [ ] Confirm with Samidul (`F4-1`) whether `F4-1` needs `knowledge_chunk` table before `F2-2` is merged.
- [ ] Accept [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) as a team.
