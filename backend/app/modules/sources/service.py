"""Sources and vocabulary service: URLs, uploads, manual notes, and terms (F2)."""

import hashlib
import uuid
from functools import lru_cache

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import create_engine, tenant_session, uuid7
from app.core.errors import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.core.queue import INGEST_QUEUE, JobQueue
from app.core.storage import FileStorage
from app.modules.sources.models import Source, SourcePage, VocabularyTerm
from app.modules.sources.parsers import detect_legacy_bangla
from app.modules.sources.schemas import (
    SourceKind,
    SourceListResponse,
    SourceManualCreate,
    SourceRead,
    SourceStatus,
    SourceUrlCreate,
    VocabularyCreate,
    VocabularyListResponse,
    VocabularyRead,
)
from app.modules.sources.upload import build_object_key, validate_upload

_logger = get_logger(__name__)

INGEST_FILE_JOB = "ingest_file_job"
"""arq function name for the file ingestion job."""

CHUNK_SOURCE_JOB = "chunk_source_job"
"""arq function name for the job that chunks already saved pages."""

QUEUE_FAILURE_REASON = "Could not start processing, please try again"
"""Shown to the user when the job could not be queued (FR-2.08)."""


# TODO(#25): switch to a shared session-factory dependency in core/db.py (agree with Samidul).
@lru_cache(maxsize=4)
def _session_factory_for_url(database_url: str) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(create_engine(database_url), expire_on_commit=False)


def _to_read(row: Source) -> SourceRead:
    return SourceRead(
        id=row.id,
        workspace_id=row.workspace_id,
        kind=row.kind,  # type: ignore[arg-type]
        title=row.title,
        url=row.url,
        s3_key=row.s3_key,
        status=row.status,  # type: ignore[arg-type]
        error_reason=row.error_reason,
        page_count=row.page_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_vocabulary_read(row: VocabularyTerm) -> VocabularyRead:
    return VocabularyRead.model_validate(row, from_attributes=True)


async def create_url_source(
    workspace_id: uuid.UUID,
    body: SourceUrlCreate,
    *,
    database_url: str,
) -> SourceRead:
    """Persist a website URL source with status 'pending'."""
    factory = _session_factory_for_url(database_url)
    url_str = str(body.url)
    title = (body.title or url_str)[:200]
    row = Source(
        workspace_id=workspace_id,
        kind="url",
        title=title,
        url=url_str,
        status="pending",
    )
    async with tenant_session(workspace_id, session_factory=factory) as session:
        session.add(row)
        await session.flush()
        await session.refresh(row)
        # TODO(#27): enqueue crawl_site_job once SSRF guard and crawler land in F2-4.
        return _to_read(row)


async def create_upload_source(
    workspace_id: uuid.UUID,
    *,
    filename: str,
    title: str | None,
    data: bytes,
    database_url: str,
    storage: FileStorage,
    queue: JobQueue,
) -> SourceRead:
    """Validate a file upload, store it in S3, create the source, and queue the job."""
    upload = validate_upload(filename, data)
    source_id = uuid7()
    s3_key = build_object_key(workspace_id, source_id, upload.filename)

    await storage.put(s3_key, upload.data)

    factory = _session_factory_for_url(database_url)
    try:
        async with tenant_session(workspace_id, session_factory=factory) as session:
            row = Source(
                id=source_id,
                workspace_id=workspace_id,
                kind="file",
                title=title or upload.filename,
                url=None,
                s3_key=s3_key,
                status="pending",
                error_reason=None,
                page_count=0,
            )
            session.add(row)
            await session.flush()
            await session.refresh(row)
            read = _to_read(row)
    except Exception as exc:
        # The row is missing, so the stored file would be an orphan.
        try:
            await storage.delete(s3_key)
        except Exception as cleanup_exc:  # noqa: BLE001 - keep the original error
            _logger.error(
                "orphan_file_delete_failed",
                s3_key=s3_key,
                error=str(cleanup_exc),
            )
        raise exc

    return await _enqueue_or_fail(INGEST_FILE_JOB, read, database_url=database_url, queue=queue)


async def _enqueue_or_fail(
    job_name: str,
    source: SourceRead,
    *,
    database_url: str,
    queue: JobQueue,
) -> SourceRead:
    """Queue the job for a saved source, or mark the source failed if the queue is down."""
    try:
        await queue.enqueue(
            job_name,
            str(source.workspace_id),
            str(source.id),
            job_id=str(source.id),
            queue_name=INGEST_QUEUE,
        )
    except Exception as exc:  # noqa: BLE001 - the source must not stay pending forever
        _logger.error("ingest_enqueue_failed", source_id=str(source.id), error=str(exc))
        await _mark_source_failed(
            source.workspace_id,
            source.id,
            QUEUE_FAILURE_REASON,
            database_url=database_url,
        )
        return await get_source(source.workspace_id, source.id, database_url=database_url)
    return source


async def _mark_source_failed(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    reason: str,
    *,
    database_url: str,
) -> None:
    """Set a source to `failed` with a short reason the user can understand."""
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        row = (
            await session.execute(select(Source).where(Source.id == source_id))
        ).scalar_one_or_none()
        if row is None:
            return
        row.status = "failed"
        row.error_reason = reason


async def create_manual_source(
    workspace_id: uuid.UUID,
    body: SourceManualCreate,
    *,
    database_url: str,
    queue: JobQueue,
) -> SourceRead:
    """Save a typed note as a source with one page, and queue the chunking job (FR-2.06)."""
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        row = Source(
            workspace_id=workspace_id,
            kind="manual",
            title=body.title,
            status="pending",
            page_count=1,
        )
        session.add(row)
        await session.flush()
        session.add(
            SourcePage(
                workspace_id=workspace_id,
                source_id=row.id,
                content_hash=hashlib.sha256(body.content.encode("utf-8")).hexdigest(),
                title=body.title,
                raw_text=body.content,
                is_legacy_bangla=detect_legacy_bangla(body.content),
            )
        )
        await session.refresh(row)
        read = _to_read(row)

    return await _enqueue_or_fail(CHUNK_SOURCE_JOB, read, database_url=database_url, queue=queue)


async def list_sources(
    workspace_id: uuid.UUID,
    *,
    database_url: str,
    status: SourceStatus | None = None,
    kind: SourceKind | None = None,
) -> SourceListResponse:
    """List sources in the current workspace, newest first."""
    factory = _session_factory_for_url(database_url)
    stmt = select(Source).order_by(Source.created_at.desc())
    if status is not None:
        stmt = stmt.where(Source.status == status)
    if kind is not None:
        stmt = stmt.where(Source.kind == kind)

    async with tenant_session(workspace_id, session_factory=factory) as session:
        rows = (await session.execute(stmt)).scalars().all()
        return SourceListResponse(items=[_to_read(r) for r in rows])


async def get_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    *,
    database_url: str,
) -> SourceRead:
    """Return a single source in the current workspace or raise NotFoundError."""
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        row = (
            await session.execute(select(Source).where(Source.id == source_id))
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Source not found")
        return _to_read(row)


async def delete_source(
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
    *,
    database_url: str,
    storage: FileStorage,
) -> None:
    """Delete a source in the current workspace (allowed even while processing)."""
    factory = _session_factory_for_url(database_url)
    s3_key: str | None = None
    async with tenant_session(workspace_id, session_factory=factory) as session:
        row = (
            await session.execute(select(Source).where(Source.id == source_id))
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Source not found")
        s3_key = row.s3_key
        # TODO(#27): the crawl job must stop if its source was deleted.
        await session.delete(row)

    if s3_key:
        try:
            await storage.delete(s3_key)
        except Exception as exc:  # noqa: BLE001 - the row is already deleted
            _logger.error("source_file_delete_failed", s3_key=s3_key, error=str(exc))


async def list_vocabulary(workspace_id: uuid.UUID, *, database_url: str) -> VocabularyListResponse:
    """List vocabulary terms in the current workspace, in alphabetical order."""
    factory = _session_factory_for_url(database_url)
    stmt = select(VocabularyTerm).order_by(func.lower(VocabularyTerm.term))
    async with tenant_session(workspace_id, session_factory=factory) as session:
        rows = (await session.scalars(stmt)).all()
        return VocabularyListResponse(items=[_to_vocabulary_read(r) for r in rows])


async def create_vocabulary_term(
    workspace_id: uuid.UUID,
    body: VocabularyCreate,
    *,
    database_url: str,
) -> VocabularyRead:
    """Add a term to the current workspace; the same term twice is a conflict (FR-2.07)."""
    factory = _session_factory_for_url(database_url)
    try:
        async with tenant_session(workspace_id, session_factory=factory) as session:
            row = VocabularyTerm(workspace_id=workspace_id, **body.model_dump())
            session.add(row)
            await session.flush()
            await session.refresh(row)
            return _to_vocabulary_read(row)
    except IntegrityError as exc:
        if "uq_vocabulary_term_ws_term" not in str(exc.orig):
            raise
        raise ConflictError(
            "This term is already in your vocabulary", code="vocabulary_term_exists"
        ) from exc


async def delete_vocabulary_term(
    workspace_id: uuid.UUID, term_id: uuid.UUID, *, database_url: str
) -> None:
    """Delete a vocabulary term from the current workspace or raise NotFoundError."""
    factory = _session_factory_for_url(database_url)
    stmt = delete(VocabularyTerm).where(VocabularyTerm.id == term_id).returning(VocabularyTerm.id)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        if await session.scalar(stmt) is None:
            raise NotFoundError("Vocabulary term not found")
