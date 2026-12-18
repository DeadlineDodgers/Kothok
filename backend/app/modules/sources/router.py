"""HTTP routes for sources and vocabulary under /api/v1."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError
from app.modules.auth.schemas import AuthUserResponse
from app.modules.auth.service import current_user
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

router = APIRouter(tags=["sources"])

_WRITE_ROLES = {"owner", "staff"}


def _require_write_role(user: AuthUserResponse) -> None:
    # TODO(#33): replace with Depends(require_role("owner", "staff")) from F1-3.
    if user.role not in _WRITE_ROLES:
        raise ForbiddenError("Only owners and staff can modify sources")


@router.post("/sources/url", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def add_url_source(
    body: SourceUrlCreate,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> SourceRead:
    """Add a website URL as a knowledge source."""
    _require_write_role(user)
    return await service.create_url_source(
        user.workspace_id,
        body,
        database_url=settings.database_url,
    )


@router.post("/sources/upload", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def upload_file_source(
    file: UploadFile = File(...),  # noqa: B008
    title: str | None = Form(default=None),
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> SourceRead:
    """Upload a PDF, DOCX, TXT, Markdown, or CSV file as a knowledge source."""
    _require_write_role(user)
    return await service.create_upload_source(
        user.workspace_id,
        filename=file.filename or "upload",
        title=title,
    )


@router.post("/sources/manual", response_model=SourceRead, status_code=status.HTTP_201_CREATED)
async def add_manual_source(
    body: SourceManualCreate,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> SourceRead:
    """Add a manual note as a knowledge source."""
    _require_write_role(user)
    return await service.create_manual_source(user.workspace_id, body)


@router.get("/sources", response_model=SourceListResponse)
async def list_sources(
    source_status: SourceStatus | None = None,
    kind: SourceKind | None = None,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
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
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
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
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> Response:
    """Delete a source and all of its derived pages, chunks, and files."""
    _require_write_role(user)
    await service.delete_source(
        user.workspace_id,
        source_id,
        database_url=settings.database_url,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/vocabulary", response_model=VocabularyListResponse)
async def list_vocabulary(
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> VocabularyListResponse:
    """List vocabulary terms for the signed-in workspace."""
    return await service.list_vocabulary(user.workspace_id)


@router.post("/vocabulary", response_model=VocabularyRead, status_code=status.HTTP_201_CREATED)
async def add_vocabulary_term(
    body: VocabularyCreate,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> VocabularyRead:
    """Add a vocabulary term with spelling variants and pronunciation."""
    _require_write_role(user)
    return await service.create_vocabulary_term(user.workspace_id, body)


@router.delete("/vocabulary/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vocabulary_term(
    term_id: uuid.UUID,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    # TODO(#32): add Depends(verify_csrf) once #51 merges.
) -> Response:
    """Delete a vocabulary term."""
    _require_write_role(user)
    await service.delete_vocabulary_term(user.workspace_id, term_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
