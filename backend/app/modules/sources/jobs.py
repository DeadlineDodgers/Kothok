"""Background worker jobs on the `ingest` queue (F2-3, NFR-R-02)."""

from __future__ import annotations

import asyncio
import hashlib
import uuid
from typing import Any

from arq import Retry
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.db import tenant_session
from app.core.logging import get_logger
from app.core.storage import FileStorage, S3Storage, StorageError
from app.modules.sources.models import Source, SourcePage
from app.modules.sources.parsers import PermanentParseError, parse_file
from app.modules.sources.service import _session_factory_for_url
from app.modules.sources.upload import detect_kind

_logger = get_logger(__name__)

MAX_INGEST_TRIES = 3

UNEXPECTED_FAILURE_REASON = "Processing failed, please try uploading again"
"""Shown when the job fails for a reason we did not plan for."""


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


async def ingest_file_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID | str,
    source_id: uuid.UUID | str,
    *,
    storage: FileStorage | None = None,
    database_url: str | None = None,
) -> None:
    """Download an uploaded file from S3, parse it with Bangla checks, and save source_page rows."""
    ws_id = workspace_id if isinstance(workspace_id, uuid.UUID) else uuid.UUID(workspace_id)
    src_id = source_id if isinstance(source_id, uuid.UUID) else uuid.UUID(source_id)
    job_try = int(ctx.get("job_try", 1))
    factory = _session_factory_for_url(database_url or get_settings().database_url)
    try:
        await _ingest(ws_id, src_id, job_try, factory, storage or S3Storage())
    except Retry:
        raise
    except Exception:
        # Unplanned error: let arq retry, but never leave the source stuck in "processing"
        if job_try < MAX_INGEST_TRIES:
            raise
        _logger.exception("ingest_unexpected_error", source_id=str(src_id), job_try=job_try)
        await _mark_failed(factory, ws_id, src_id, UNEXPECTED_FAILURE_REASON)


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

    # 3. CPU-heavy parsing in a worker thread so the event loop stays free
    try:
        pages = await asyncio.to_thread(parse_file, kind, data)
    except PermanentParseError as exc:
        await _mark_failed(factory, ws_id, src_id, str(exc))
        return

    # 4. One transaction: delete old pages (idempotent), insert new pages, mark done
    try:
        async with tenant_session(ws_id, session_factory=factory) as session:
            row = (
                await session.execute(select(Source).where(Source.id == src_id))
            ).scalar_one_or_none()
            if row is None:
                return
            await session.execute(delete(SourcePage).where(SourcePage.source_id == src_id))
            for page in pages:
                content_hash = hashlib.sha256(page.text.encode("utf-8")).hexdigest()
                session.add(
                    SourcePage(
                        workspace_id=ws_id,
                        source_id=src_id,
                        url=row.url,
                        content_hash=content_hash,
                        title=row.title,
                        raw_text=page.text,
                        is_legacy_bangla=page.is_legacy_bangla,
                    )
                )
            row.status = "done"
            row.page_count = len(pages)
            row.error_reason = None
            # TODO(#28): trigger chunk_source_job instead of marking done directly.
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
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Split parsed source pages into structure-aware knowledge chunks."""
    # TODO(#28): implement structure-aware chunker writing pending knowledge_chunk rows.
    _ = (ctx, workspace_id, source_id)
