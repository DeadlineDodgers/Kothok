"""Source CRUD service (F2-2) with 501 stubs for upload, manual, and vocabulary."""

import uuid
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import create_engine, tenant_session
from app.core.errors import AppError, NotFoundError
from app.modules.sources.models import Source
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
) -> SourceRead:
    """Validate file, upload to S3, create source, and enqueue ingest_file_job."""
    # TODO(#26): validate file type/size (<= 20 MB), upload to SeaweedFS, enqueue ingest_file_job.
    _ = (workspace_id, filename, title)
    raise AppError("File upload is not implemented yet", code="not_implemented", status_code=501)


async def create_manual_source(workspace_id: uuid.UUID, body: SourceManualCreate) -> SourceRead:
    """Store a manual note as a source and enqueue chunk_source_job."""
    # TODO(#29): persist manual source + source_page and enqueue chunk_source_job.
    _ = (workspace_id, body)
    raise AppError("Manual source is not implemented yet", code="not_implemented", status_code=501)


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
) -> None:
    """Delete a source in the current workspace (allowed even while processing)."""
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        row = (
            await session.execute(select(Source).where(Source.id == source_id))
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Source not found")
        # TODO(#26): delete uploaded file from SeaweedFS if row.s3_key is set.
        # TODO(#27): the crawl job must stop if its source was deleted.
        # TODO(#28): source_page and knowledge_chunk rows cascade via FK.
        await session.delete(row)


async def list_vocabulary(workspace_id: uuid.UUID) -> VocabularyListResponse:
    """List vocabulary terms for the current workspace."""
    # TODO(#29): query vocabulary_term rows inside tenant_session(workspace_id).
    _ = workspace_id
    raise AppError("Vocabulary is not implemented yet", code="not_implemented", status_code=501)


async def create_vocabulary_term(
    workspace_id: uuid.UUID,
    body: VocabularyCreate,
) -> VocabularyRead:
    """Add a vocabulary term to the current workspace."""
    # TODO(#29): insert vocabulary_term inside tenant_session(workspace_id).
    _ = (workspace_id, body)
    raise AppError("Vocabulary is not implemented yet", code="not_implemented", status_code=501)


async def delete_vocabulary_term(workspace_id: uuid.UUID, term_id: uuid.UUID) -> None:
    """Delete a vocabulary term from the current workspace."""
    # TODO(#29): delete vocabulary_term inside tenant_session(workspace_id).
    _ = (workspace_id, term_id)
    raise AppError("Vocabulary is not implemented yet", code="not_implemented", status_code=501)
