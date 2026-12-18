"""Stub service returning fixed example data for the F2-1 contract."""

import uuid
from datetime import UTC, datetime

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

_STUB_SOURCE_ID = uuid.UUID("0193f000-0000-7000-8000-000000000001")
_STUB_VOCAB_ID = uuid.UUID("0193f000-0000-7000-8000-000000000002")
_STUB_TIME = datetime(2026, 12, 18, 0, 0, 0, tzinfo=UTC)


def _example_source(
    workspace_id: uuid.UUID,
    *,
    kind: SourceKind = "url",
    title: str = "Example shop website",
    url: str | None = "https://example.com",
    s3_key: str | None = None,
    status: SourceStatus = "pending",
) -> SourceRead:
    return SourceRead(
        id=_STUB_SOURCE_ID,
        workspace_id=workspace_id,
        kind=kind,
        title=title,
        url=url,
        s3_key=s3_key,
        status=status,
        error_reason=None,
        page_count=0,
        created_at=_STUB_TIME,
        updated_at=_STUB_TIME,
    )


async def create_url_source(workspace_id: uuid.UUID, body: SourceUrlCreate) -> SourceRead:
    """Create a website URL source and enqueue crawl_site_job."""
    # TODO(#27): persist source, run SSRF check, and enqueue crawl_site_job.
    return _example_source(
        workspace_id,
        kind="url",
        title=body.title or str(body.url),
        url=str(body.url),
    )


async def create_upload_source(
    workspace_id: uuid.UUID,
    *,
    filename: str,
    title: str | None,
) -> SourceRead:
    """Validate file, upload to S3, create source, and enqueue ingest_file_job."""
    # TODO(#26): validate file type/size (<= 20 MB), upload to SeaweedFS, enqueue ingest_file_job.
    return _example_source(
        workspace_id,
        kind="file",
        title=title or filename,
        url=None,
        s3_key=f"{workspace_id}/sources/{_STUB_SOURCE_ID}/{filename}",
    )


async def create_manual_source(workspace_id: uuid.UUID, body: SourceManualCreate) -> SourceRead:
    """Store a manual note as a source and enqueue chunk_source_job."""
    # TODO(#29): persist manual source_page and enqueue chunk_source_job.
    return _example_source(
        workspace_id,
        kind="manual",
        title=body.title,
        url=None,
        status="done",
    )


async def list_sources(
    workspace_id: uuid.UUID,
    *,
    status: SourceStatus | None = None,
    kind: SourceKind | None = None,
) -> SourceListResponse:
    """List sources in the current workspace."""
    # TODO(#25): query sources inside tenant_session(workspace_id) with optional filters.
    _ = (status, kind)
    return SourceListResponse(items=[_example_source(workspace_id)])


async def get_source(workspace_id: uuid.UUID, source_id: uuid.UUID) -> SourceRead:
    """Return a single source by ID."""
    # TODO(#25): fetch source from DB inside tenant_session(workspace_id) or raise NotFoundError.
    return _example_source(workspace_id).model_copy(update={"id": source_id})


async def delete_source(workspace_id: uuid.UUID, source_id: uuid.UUID) -> None:
    """Delete a source, its S3 file, pages, and chunks."""
    # TODO(#25): delete source, chunks, pages, and S3 object inside tenant_session(workspace_id).
    _ = (workspace_id, source_id)


async def list_vocabulary(workspace_id: uuid.UUID) -> VocabularyListResponse:
    """List vocabulary terms for the current workspace."""
    # TODO(#29): query vocabulary_term rows inside tenant_session(workspace_id).
    return VocabularyListResponse(
        items=[
            VocabularyRead(
                id=_STUB_VOCAB_ID,
                workspace_id=workspace_id,
                term="কথক",
                variants=["kothok", "kothok ai"],
                pronunciation="ko-thok",
                created_at=_STUB_TIME,
            )
        ]
    )


async def create_vocabulary_term(
    workspace_id: uuid.UUID,
    body: VocabularyCreate,
) -> VocabularyRead:
    """Add a vocabulary term to the current workspace."""
    # TODO(#29): insert vocabulary_term inside tenant_session(workspace_id).
    return VocabularyRead(
        id=_STUB_VOCAB_ID,
        workspace_id=workspace_id,
        term=body.term,
        variants=body.variants,
        pronunciation=body.pronunciation,
        created_at=_STUB_TIME,
    )


async def delete_vocabulary_term(workspace_id: uuid.UUID, term_id: uuid.UUID) -> None:
    """Delete a vocabulary term from the current workspace."""
    # TODO(#29): delete vocabulary_term inside tenant_session(workspace_id).
    _ = (workspace_id, term_id)
