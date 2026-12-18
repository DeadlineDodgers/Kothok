"""HTTP routes for agent versions, vertical packs, and audit logs under /api/v1 (F5-1)."""

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.modules.agents import service
from app.modules.agents.schemas import (
    AgentGenerateRequest,
    AgentVersionCreate,
    AgentVersionListResponse,
    AgentVersionRead,
    AuditLogListResponse,
    VerticalPackRead,
)
from app.modules.auth.schemas import WorkspaceUser
from app.modules.auth.service import require_role

router = APIRouter(tags=["agents"])


@router.get("/agents/versions", response_model=AgentVersionListResponse)
async def list_agent_versions(
    user: WorkspaceUser = Depends(require_role("owner", "staff", "reviewer")),  # noqa: B008
) -> AgentVersionListResponse:
    """List agent versions for the signed-in workspace."""
    return await service.list_versions(user.workspace_id)


@router.get("/agents/versions/{version_id}", response_model=AgentVersionRead)
async def get_agent_version(
    version_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff", "reviewer")),  # noqa: B008
) -> AgentVersionRead:
    """Get a single agent version by ID."""
    return await service.get_version(user.workspace_id, version_id)


@router.post(
    "/agents/generate",
    response_model=AgentVersionRead,
    status_code=status.HTTP_201_CREATED,
)
async def generate_agent_version(
    body: AgentGenerateRequest,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> AgentVersionRead:
    """Generate an initial agent version from the workspace's vertical pack."""
    return await service.generate_version(user.workspace_id, user.user_id, body)


@router.post(
    "/agents/versions",
    response_model=AgentVersionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_agent_version(
    body: AgentVersionCreate,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> AgentVersionRead:
    """Create a new immutable agent version."""
    return await service.create_version(user.workspace_id, user.user_id, body)


@router.post("/agents/versions/{version_id}/restore", response_model=AgentVersionRead)
async def restore_agent_version(
    version_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> AgentVersionRead:
    """Restore a retired agent version back to live."""
    return await service.restore_version(user.workspace_id, user.user_id, version_id)


@router.post("/agents/versions/{version_id}/publish", response_model=AgentVersionRead)
async def publish_agent_version(
    version_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> AgentVersionRead:
    """Publish a ready agent version to live."""
    return await service.publish_version(user.workspace_id, user.user_id, version_id)


@router.get("/agents/vertical-pack", response_model=VerticalPackRead)
async def get_vertical_pack(
    user: WorkspaceUser = Depends(require_role("owner", "staff", "reviewer")),  # noqa: B008
) -> VerticalPackRead:
    """Return the vertical pack rules for the signed-in workspace."""
    return await service.get_vertical_pack(user.workspace_id)


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    entity_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user: WorkspaceUser = Depends(require_role("owner", "reviewer")),  # noqa: B008
) -> AuditLogListResponse:
    """List immutable audit log entries for the signed-in workspace."""
    return await service.list_audit_logs(
        user.workspace_id,
        entity_type=entity_type,
        limit=limit,
    )
