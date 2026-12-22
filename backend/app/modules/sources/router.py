"""HTTP routes for sources and vocabulary under /api/v1."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.queue import JobQueue
from app.core.storage import FileStorage
from app.modules.auth.schemas import WorkspaceUser
from app.modules.auth.service import current_workspace_user, require_role
from app.modules.sources import service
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
from app.modules.sources.upload import MAX_UPLOAD_BYTES, READ_CHUNK_BYTES, FileTooLargeError

router = APIRouter(tags=["sources"])


def get_file_storage(settings: Settings = Depends(get_settings)) -> FileStorage:  # noqa: B008
    """Return the configured file storage backend (ADR-0017)."""
    from app.core.storage import S3Storage

    return S3Storage(settings)


def get_job_queue(settings: Settings = Depends(get_settings)) -> JobQueue:  # noqa: B008
    """Return the configured background job queue (ADR-0014)."""
    from app.core.queue import ArqQueue

    return ArqQueue(settings)


async def _read_upload(file: UploadFile) -> bytes:
    """Read an upload in pieces, stopping as soon as it is over the limit."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise FileTooLargeError("File is larger than 20 MB")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/sources/url", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def add_url_source(
    body: SourceUrlCreate,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SourceRead:
    """Add a website URL as a knowledge source."""
    return await service.create_url_source(
        user.workspace_id,
        body,
        database_url=settings.database_url,
    )


@router.post("/sources/upload", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def upload_file_source(
    file: UploadFile = File(...),  # noqa: B008
    title: str | None = Form(default=None),
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    storage: FileStorage = Depends(get_file_storage),  # noqa: B008
    queue: JobQueue = Depends(get_job_queue),  # noqa: B008
) -> SourceRead:
    """Upload a PDF, DOCX, TXT, Markdown, or CSV file as a knowledge source."""
    data = await _read_upload(file)
    return await service.create_upload_source(
        user.workspace_id,
        filename=file.filename or "upload",
        title=title,
        data=data,
        database_url=settings.database_url,
        storage=storage,
        queue=queue,
    )


@router.post("/sources/manual", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def add_manual_source(
    body: SourceManualCreate,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    queue: JobQueue = Depends(get_job_queue),  # noqa: B008
) -> SourceRead:
    """Add a manual note as a knowledge source."""
    return await service.create_manual_source(
        user.workspace_id,
        body,
        database_url=settings.database_url,
        queue=queue,
    )


@router.get("/sources", response_model=SourceListResponse)
async def list_sources(
    source_status: SourceStatus | None = None,
    kind: SourceKind | None = None,
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SourceListResponse:
    """List sources for the signed-in workspace."""
    return await service.list_sources(
        user.workspace_id,
        database_url=settings.database_url,
        status=source_status,
        kind=kind,
    )


@router.get("/sources/{source_id}", response_model=SourceRead)
async def get_source(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SourceRead:
    """Get a single source by ID."""
    return await service.get_source(
        user.workspace_id,
        source_id,
        database_url=settings.database_url,
    )


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    storage: FileStorage = Depends(get_file_storage),  # noqa: B008
) -> Response:
    """Delete a source and all of its derived pages, chunks, and files."""
    await service.delete_source(
        user.workspace_id,
        source_id,
        database_url=settings.database_url,
        storage=storage,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vocabulary", response_model=VocabularyListResponse)
async def list_vocabulary(
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> VocabularyListResponse:
    """List vocabulary terms for the signed-in workspace."""
    return await service.list_vocabulary(user.workspace_id, database_url=settings.database_url)


@router.post("/vocabulary", response_model=VocabularyRead, status_code=status.HTTP_201_CREATED)
async def add_vocabulary_term(
    body: VocabularyCreate,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> VocabularyRead:
    """Add a vocabulary term with spelling variants and pronunciation."""
    return await service.create_vocabulary_term(
        user.workspace_id, body, database_url=settings.database_url
    )


@router.delete("/vocabulary/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vocabulary_term(
    term_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> Response:
    """Delete a vocabulary term."""
    await service.delete_vocabulary_term(
        user.workspace_id, term_id, database_url=settings.database_url
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
