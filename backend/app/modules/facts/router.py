"""HTTP routes for facts and knowledge releases under /api/v1 (F3)."""

import uuid

from fastapi import APIRouter, Body, Depends, Query, status

from app.modules.auth.schemas import WorkspaceUser
from app.modules.auth.service import current_workspace_user, require_role
from app.modules.facts import service
from app.modules.facts.schemas import (
    FactApprove,
    FactHistoryResponse,
    FactListResponse,
    FactRead,
    FactUpdate,
    KnowledgeReleaseRead,
    MissingFactListResponse,
    ReleaseCreate,
    ReleasePreview,
    ReviewStatus,
    SourceTextRead,
)

router = APIRouter(tags=["facts"])


@router.get("/facts", response_model=FactListResponse)
async def list_facts(
    review_status: ReviewStatus | None = Query(default=None, alias="status"),  # noqa: B008
    source_id: uuid.UUID | None = None,
    conflicts_only: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> FactListResponse:
    """List the workspace's facts with their sources and conflicts."""
    return await service.list_facts(
        user.workspace_id,
        status=review_status,
        source_id=source_id,
        conflicts_only=conflicts_only,
        limit=limit,
        offset=offset,
    )


@router.get("/facts/missing", response_model=MissingFactListResponse)
async def list_missing_facts(
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> MissingFactListResponse:
    """List expected facts that no source contains."""
    return await service.list_missing_facts(user.workspace_id)


@router.patch("/facts/{fact_id}", response_model=FactRead)
async def update_fact(
    fact_id: uuid.UUID,
    body: FactUpdate,
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> FactRead:
    """Edit a fact."""
    return await service.update_fact(user, fact_id, body)


@router.post("/facts/{fact_id}/approve", response_model=FactRead)
async def approve_fact(
    fact_id: uuid.UUID,
    body: FactApprove = Body(default_factory=FactApprove),  # noqa: B008
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> FactRead:
    """Approve a fact."""
    return await service.approve_fact(user, fact_id, body)


@router.post("/facts/{fact_id}/reject", response_model=FactRead)
async def reject_fact(
    fact_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> FactRead:
    """Reject a fact."""
    return await service.reject_fact(user, fact_id)


@router.get("/facts/{fact_id}/history", response_model=FactHistoryResponse)
async def get_fact_history(
    fact_id: uuid.UUID,
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> FactHistoryResponse:
    """List who approved, edited, or rejected a fact, and when."""
    return await service.fact_history(user, fact_id)


@router.get("/knowledge/sources/{source_id}", response_model=SourceTextRead)
async def get_source_text(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> SourceTextRead:
    """Return the text of a source and its review state."""
    return await service.get_source_text(user.workspace_id, source_id)


@router.post("/knowledge/sources/{source_id}/approve", response_model=SourceTextRead)
async def approve_source_text(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> SourceTextRead:
    """Approve the text of a source."""
    return await service.approve_source_text(user, source_id)


@router.post("/knowledge/sources/{source_id}/reject", response_model=SourceTextRead)
async def reject_source_text(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> SourceTextRead:
    """Reject the text of a source."""
    return await service.reject_source_text(user, source_id)


@router.post(
    "/knowledge/sources/{source_id}/extract",
    response_model=SourceTextRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_extraction(
    source_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff")),  # noqa: B008
) -> SourceTextRead:
    """Look for facts again in a source."""
    return await service.start_extraction(user.workspace_id, source_id)


@router.get("/knowledge/releases/next", response_model=ReleasePreview)
async def preview_release(
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> ReleasePreview:
    """Show what the next knowledge release would change."""
    return await service.preview_release(user.workspace_id)


@router.post(
    "/knowledge/releases",
    response_model=KnowledgeReleaseRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_release(
    body: ReleaseCreate = Body(default_factory=ReleaseCreate),  # noqa: B008
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> KnowledgeReleaseRead:
    """Make the next knowledge release ("Update knowledge")."""
    return await service.create_release(user, body)
