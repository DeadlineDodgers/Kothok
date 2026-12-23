"""Workspaces, members, and invites HTTP routes (F1-3)."""

import uuid

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError
from app.modules.auth.schemas import AuthUserResponse, WorkspaceUser
from app.modules.auth.service import current_user, require_role
from app.modules.workspaces import service
from app.modules.workspaces.schemas import (
    InviteCreate,
    InviteRead,
    MemberRead,
    MemberRoleUpdate,
    WorkspaceCreate,
    WorkspaceRead,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _ensure_same_workspace(workspace_id: uuid.UUID, user: WorkspaceUser) -> None:
    if workspace_id != user.workspace_id:
        raise ForbiddenError("Workspace does not match active session")


@router.get("", response_model=list[WorkspaceRead])
async def list_workspaces(
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> list[WorkspaceRead]:
    """List workspaces the signed-in user belongs to (FR-1.07)."""
    return await service.list_workspaces(user.user_id)


@router.post("", response_model=WorkspaceRead, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    body: WorkspaceCreate,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> WorkspaceRead:
    """Create a new workspace and assign caller as owner (FR-1.03)."""
    dev_login = settings.dev_login_enabled and settings.app_env != "production"
    return await service.create_workspace(
        user.user_id, body, dev_email=user.email if dev_login else None
    )


@router.get("/{workspace_id}", response_model=WorkspaceRead)
async def get_workspace(
    workspace_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff", "reviewer")),  # noqa: B008
) -> WorkspaceRead:
    """Get a single workspace."""
    _ensure_same_workspace(workspace_id, user)
    return await service.get_workspace(workspace_id)


@router.get("/{workspace_id}/members", response_model=list[MemberRead])
async def list_members(
    workspace_id: uuid.UUID,
    user: WorkspaceUser = Depends(require_role("owner", "staff", "reviewer")),  # noqa: B008
) -> list[MemberRead]:
    """List members of a workspace."""
    _ensure_same_workspace(workspace_id, user)
    return await service.list_members(workspace_id)


@router.post(
    "/{workspace_id}/invites",
    response_model=InviteRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    workspace_id: uuid.UUID,
    body: InviteCreate,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> InviteRead:
    """Invite a teammate by email with a workspace role (FR-1.05)."""
    _ensure_same_workspace(workspace_id, user)
    return await service.create_invite(workspace_id, user.user_id, body)


@router.patch("/{workspace_id}/members/{user_id}", response_model=MemberRead)
async def update_member_role(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    body: MemberRoleUpdate,
    user: WorkspaceUser = Depends(require_role("owner")),  # noqa: B008
) -> MemberRead:
    """Update a workspace member's role (FR-1.05)."""
    _ensure_same_workspace(workspace_id, user)
    return await service.update_member_role(workspace_id, user_id, body)
