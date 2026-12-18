"""Workspaces, members, and invites API contract stubs (F1-1)."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status

from app.modules.auth.schemas import AuthUserResponse, WorkspaceUser
from app.modules.auth.service import current_user, current_workspace_user
from app.modules.workspaces.schemas import (
    InviteCreate,
    InviteRead,
    MemberRead,
    MemberRoleUpdate,
    WorkspaceCreate,
    WorkspaceRead,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])

_STUB_WORKSPACE_ID = uuid.UUID("0193a000-0000-7000-8000-000000000001")


@router.get("", response_model=list[WorkspaceRead])
async def list_workspaces(
    _user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> list[WorkspaceRead]:
    """List workspaces the signed-in user belongs to (FR-1.07)."""
    # TODO(#33): Query workspaces via app.user_id RLS policy.
    return [
        WorkspaceRead(
            id=_STUB_WORKSPACE_ID,
            name="Demo Shop",
            website_url="https://demo-shop.local",
            vertical="ecommerce",
            languages=["bn", "en"],
            timezone="Asia/Dhaka",
            created_at=datetime.now(UTC),
        )
    ]


@router.post("", response_model=WorkspaceRead, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    body: WorkspaceCreate,
    _user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> WorkspaceRead:
    """Create a new workspace and assign caller as owner (FR-1.03)."""
    # TODO(#33): Insert workspace + owner membership inside DB transaction.
    return WorkspaceRead(
        id=_STUB_WORKSPACE_ID,
        name=body.name,
        website_url=body.website_url,
        vertical=body.vertical,
        languages=body.languages,
        timezone=body.timezone,
        created_at=datetime.now(UTC),
    )


@router.get("/{workspace_id}", response_model=WorkspaceRead)
async def get_workspace(
    workspace_id: uuid.UUID,
    _user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> WorkspaceRead:
    """Get a single workspace."""
    # TODO(#33): Check membership role and query inside tenant_session(workspace_id).
    return WorkspaceRead(
        id=workspace_id,
        name="Demo Shop",
        website_url="https://demo-shop.local",
        vertical="ecommerce",
        languages=["bn", "en"],
        timezone="Asia/Dhaka",
        created_at=datetime.now(UTC),
    )


@router.get("/{workspace_id}/members", response_model=list[MemberRead])
async def list_members(
    workspace_id: uuid.UUID,
    user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> list[MemberRead]:
    """List members of a workspace."""
    # TODO(#33): Check membership and query memberships inside tenant_session(workspace_id).
    _ = workspace_id
    return [
        MemberRead(
            user_id=user.user_id,
            email=user.email,
            name="Demo Owner",
            role="owner",
            joined_at=datetime.now(UTC),
        )
    ]


@router.post(
    "/{workspace_id}/invites",
    response_model=InviteRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    workspace_id: uuid.UUID,
    body: InviteCreate,
    _user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> InviteRead:
    """Invite a teammate by email with a workspace role (FR-1.05)."""
    # TODO(#33): Require owner role + CSRF, insert invite inside tenant_session(workspace_id).
    return InviteRead(
        id=uuid.UUID("01933b4a-0000-7000-8000-000000000099"),
        workspace_id=workspace_id,
        email=body.email,
        role=body.role,
        accepted_at=None,
        created_at=datetime.now(UTC),
    )


@router.patch("/{workspace_id}/members/{user_id}", response_model=MemberRead)
async def update_member_role(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    body: MemberRoleUpdate,
    _user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
) -> MemberRead:
    """Update a workspace member's role (FR-1.05)."""
    # TODO(#33): Require owner role + CSRF, enforce last-owner guard, update in DB.
    _ = workspace_id
    return MemberRead(
        user_id=user_id,
        email="member@demo.local",
        name="Demo Member",
        role=body.role,
        joined_at=datetime.now(UTC),
    )
