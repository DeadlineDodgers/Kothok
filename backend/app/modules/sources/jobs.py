"""Background worker jobs on the `ingest` queue (F2-3, F2-5, NFR-R-02)."""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from collections.abc import Coroutine
from typing import Any

from arq import Retry
from sqlalchemy import delete, exists, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.db import tenant_session, uuid7
from app.core.logging import get_logger
from app.core.storage import FileStorage, S3Storage, StorageError
from app.modules.sources.chunker import MAX_CHUNKS_PER_SOURCE, ChunkDraft, chunk_text
from app.modules.sources.models import KnowledgeChunk, Source, SourcePage
from app.modules.sources.parsers import ParsedPage, PermanentParseError, parse_file
from app.modules.sources.service import _session_factory_for_url
from app.modules.sources.upload import FileKind, detect_kind

_logger = get_logger(__name__)

MAX_INGEST_TRIES = 3

UNEXPECTED_FAILURE_REASON = "Processing failed, please add it again"
"""Shown when the job fails for a reason we did not plan for."""


async def _run_guarded(
    job: Coroutine[Any, Any, None],
    *,
    factory: async_sessionmaker[AsyncSession],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    job_try: int,
) -> None:
    """Let arq retry unplanned errors, but never leave the source stuck in "processing"."""
    try:
        await job
    except Retry:
        raise
    except Exception:
        if job_try < MAX_INGEST_TRIES:
            raise
        _logger.exception("ingest_unexpected_error", source_id=str(source_id), job_try=job_try)
        await _mark_failed(factory, workspace_id, source_id, UNEXPECTED_FAILURE_REASON)


def _short_reason(message: str) -> str:
    return message.strip()[:250] or "File processing failed"


async def _mark_failed(
    factory: async_sessionmaker[AsyncSession],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    reason: str,
) -> None:
    try:
        async with tenant_session(workspace_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == source_id))
            ).scalar_one_or_none()
            if row is not None:
                row.status = "failed"
                row.error_reason = _short_reason(reason)
    except SQLAlchemyError:
        _logger.exception("ingest_mark_failed_db_error", source_id=str(source_id))


def _chunk_parsed_pages(
    pages: list[ParsedPage],
    *,
    is_csv: bool,
) -> list[tuple[ParsedPage, list[ChunkDraft]]]:
    """Chunk parsed pages in a worker thread and enforce the per-source chunk cap."""
    bundled: list[tuple[ParsedPage, list[ChunkDraft]]] = []
    total = 0
    for page in pages:
        drafts = chunk_text(page.text, is_csv=is_csv)
        total += len(drafts)
        if total > MAX_CHUNKS_PER_SOURCE:
            raise PermanentParseError("Source exceeds 20,000 chunk limit")
        bundled.append((page, drafts))
    return bundled


async def _has_reviewed_chunks(session: AsyncSession, source_id: uuid.UUID) -> bool:
    """True if any chunk of the source left "pending" (approved chunks belong to releases)."""
    return bool(
        await session.scalar(
            select(
                exists().where(
                    KnowledgeChunk.source_id == source_id,
                    KnowledgeChunk.review_status != "pending",
                )
            )
        )
    )


async def _persist_pages_and_chunks(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    source: Source,
    bundled: list[tuple[ParsedPage, list[ChunkDraft]]],
) -> None:
    """Replace pages and chunks for `source` and mark it done in the current transaction."""
    await session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.source_id == source.id))
    await session.execute(delete(SourcePage).where(SourcePage.source_id == source.id))

    for page, drafts in bundled:
        page_id = uuid7()
        content_hash = hashlib.sha256(page.text.encode("utf-8")).hexdigest()
        session.add(
            SourcePage(
                id=page_id,
                workspace_id=workspace_id,
                source_id=source.id,
                url=source.url,
                content_hash=content_hash,
                title=source.title,
                raw_text=page.text,
                is_legacy_bangla=page.is_legacy_bangla,
            )
        )
        await session.flush()
        for draft in drafts:
            session.add(
                KnowledgeChunk(
                    id=uuid7(),
                    workspace_id=workspace_id,
                    source_id=source.id,
                    source_page_id=page_id,
                    content=draft.content,
                    heading_path=draft.heading_path,
                    review_status="pending",
                )
            )

    source.status = "done"
    source.page_count = len(bundled)
    source.error_reason = None


async def ingest_file_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID | str,
    source_id: uuid.UUID | str,
    *,
    storage: FileStorage | None = None,
    database_url: str | None = None,
) -> None:
    """Download an uploaded file, parse and chunk it, and save pages + chunks atomically."""
    ws_id = workspace_id if isinstance(workspace_id, uuid.UUID) else uuid.UUID(workspace_id)
    src_id = source_id if isinstance(source_id, uuid.UUID) else uuid.UUID(source_id)
    job_try = int(ctx.get("job_try", 1))
    factory = _session_factory_for_url(database_url or get_settings().database_url)
    await _run_guarded(
        _ingest(ws_id, src_id, job_try, factory, storage or S3Storage()),
        factory=factory,
        workspace_id=ws_id,
        source_id=src_id,
        job_try=job_try,
    )


async def _ingest(
    ws_id: uuid.UUID,
    src_id: uuid.UUID,
    job_try: int,
    factory: async_sessionmaker[AsyncSession],
    store: FileStorage,
) -> None:

    # 1. Short transaction: verify source exists and set status = "processing"
    try:
        async with tenant_session(ws_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == src_id))
            ).scalar_one_or_none()
            if row is None:
                return
            s3_key = row.s3_key
            if not s3_key:
                row.status = "failed"
                row.error_reason = "Missing uploaded file reference"
                return
            row.status = "processing"
            row.error_reason = None
    except SQLAlchemyError as exc:
        if job_try < MAX_INGEST_TRIES:
            raise Retry(defer=2**job_try) from exc
        await _mark_failed(factory, ws_id, src_id, "Database error while starting file job")
        return

    # 2. Download from S3 (temporary StorageError retries up to MAX_INGEST_TRIES)
    try:
        data = await store.get(s3_key)
    except StorageError as exc:
        if job_try < MAX_INGEST_TRIES:
            raise Retry(defer=2**job_try) from exc
        await _mark_failed(factory, ws_id, src_id, "Could not download file from storage")
        return

    filename = s3_key.rsplit("/", maxsplit=1)[-1]
    kind = detect_kind(filename, data)
    if kind is None:
        await _mark_failed(factory, ws_id, src_id, "Unsupported or corrupted file format")
        return

    # 3. CPU-heavy parsing + chunking in worker threads so the event loop stays free
    try:
        pages = await asyncio.to_thread(parse_file, kind, data)
        bundled = await asyncio.to_thread(_chunk_parsed_pages, pages, is_csv=(kind is FileKind.CSV))
    except PermanentParseError as exc:
        await _mark_failed(factory, ws_id, src_id, str(exc))
        return

    # 4. One atomic transaction: replace pages + chunks and mark source done
    try:
        async with tenant_session(ws_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == src_id))
            ).scalar_one_or_none()
            if row is None:
                return
            if await _has_reviewed_chunks(session, src_id):
                # Pages cascade to chunks, so never replace a source with reviewed chunks.
                _logger.warning("ingest_skipped_reviewed_chunks", source_id=str(src_id))
                row.status = "done"
                return
            await _persist_pages_and_chunks(
                session, workspace_id=ws_id, source=row, bundled=bundled
            )
    except SQLAlchemyError as exc:
        if job_try < MAX_INGEST_TRIES:
            raise Retry(defer=2**job_try) from exc
        await _mark_failed(factory, ws_id, src_id, "Database error while saving parsed pages")
        return


async def crawl_site_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Crawl a website with SSRF guard, page/depth limits, and browser fallback."""
    # TODO(#27): implement robots.txt, SSRF guard, httpx/trafilatura, and Playwright fallback.
    _ = (ctx, workspace_id, source_id)


async def chunk_source_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID | str,
    source_id: uuid.UUID | str,
    *,
    database_url: str | None = None,
) -> None:
    """Re-chunk saved source_page rows into pending knowledge_chunk rows (idempotent)."""
    ws_id = workspace_id if isinstance(workspace_id, uuid.UUID) else uuid.UUID(workspace_id)
    src_id = source_id if isinstance(source_id, uuid.UUID) else uuid.UUID(source_id)
    job_try = int(ctx.get("job_try", 1))
    factory = _session_factory_for_url(database_url or get_settings().database_url)
    await _run_guarded(
        _chunk_source(ws_id, src_id, job_try, factory),
        factory=factory,
        workspace_id=ws_id,
        source_id=src_id,
        job_try=job_try,
    )


async def _chunk_source(
    ws_id: uuid.UUID,
    src_id: uuid.UUID,
    job_try: int,
    factory: async_sessionmaker[AsyncSession],
) -> None:

    try:
        async with tenant_session(ws_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == src_id))
            ).scalar_one_or_none()
            if row is None:
                return
            pages = (
                (
                    await session.execute(
                        select(SourcePage)
                        .where(SourcePage.source_id == src_id)
                        .order_by(SourcePage.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            page_texts = [(p.id, p.raw_text) for p in pages]
            is_csv = bool(row.s3_key and row.s3_key.lower().endswith(".csv"))
            # A typed note has its title in a separate field, so the text may not repeat it.
            doc_title = row.title if row.kind == "manual" else None
    except SQLAlchemyError as exc:
        if job_try < MAX_INGEST_TRIES:
            raise Retry(defer=2**job_try) from exc
        await _mark_failed(factory, ws_id, src_id, "Database error while loading pages")
        return

    def _chunk_saved() -> list[tuple[uuid.UUID, list[ChunkDraft]]]:
        out: list[tuple[uuid.UUID, list[ChunkDraft]]] = []
        total = 0
        for page_id, raw_text in page_texts:
            drafts = chunk_text(raw_text, is_csv=is_csv, doc_title=doc_title)
            total += len(drafts)
            if total > MAX_CHUNKS_PER_SOURCE:
                raise PermanentParseError("Source exceeds 20,000 chunk limit")
            out.append((page_id, drafts))
        return out

    try:
        chunked_pages = await asyncio.to_thread(_chunk_saved)
    except PermanentParseError as exc:
        await _mark_failed(factory, ws_id, src_id, str(exc))
        return

    try:
        async with tenant_session(ws_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == src_id))
            ).scalar_one_or_none()
            if row is None:
                return
            # Keep reviewed chunks: they may belong to a published knowledge release (ADR-0026).
            await session.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.source_id == src_id,
                    KnowledgeChunk.review_status == "pending",
                )
            )
            for page_id, drafts in chunked_pages:
                for draft in drafts:
                    session.add(
                        KnowledgeChunk(
                            id=uuid7(),
                            workspace_id=ws_id,
                            source_id=src_id,
                            source_page_id=page_id,
                            content=draft.content,
                            heading_path=draft.heading_path,
                            review_status="pending",
                        )
                    )
            row.status = "done"
            row.error_reason = None
    except SQLAlchemyError as exc:
        if job_try < MAX_INGEST_TRIES:
            raise Retry(defer=2**job_try) from exc
        await _mark_failed(factory, ws_id, src_id, "Database error while saving chunks")
        return
