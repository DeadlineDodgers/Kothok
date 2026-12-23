"""Workspaces, memberships, and invites service (F1-3)."""

import uuid
from typing import cast

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core.db import get_session_factory, tenant_session, user_session, uuid7
from app.core.errors import AppError, ConflictError, NotFoundError
from app.modules.auth.models import AppUser
from app.modules.auth.schemas import WorkspaceRole
from app.modules.workspaces.models import Invite, Membership, Workspace
from app.modules.workspaces.schemas import (
    InviteCreate,
    InviteRead,
    Language,
    MemberRead,
    MemberRoleUpdate,
    Vertical,
    WorkspaceCreate,
    WorkspaceRead,
)


def _to_workspace_read(row: Workspace) -> WorkspaceRead:
    return WorkspaceRead(
        id=row.id,
        name=row.name,
        website_url=row.website_url,
        vertical=cast(Vertical, row.vertical),
        languages=cast(list[Language], list(row.languages)),
        timezone=row.timezone,
        created_at=row.created_at,
    )


async def list_workspaces(user_id: uuid.UUID) -> list[WorkspaceRead]:
    """List workspaces the signed-in user belongs to via app.user_id RLS."""
    async with user_session(user_id) as session:
        rows = (
            (await session.execute(select(Workspace).order_by(Workspace.created_at.asc())))
            .scalars()
            .all()
        )
        return [_to_workspace_read(r) for r in rows]


async def create_workspace(
    user_id: uuid.UUID,
    body: WorkspaceCreate,
    *,
    dev_email: str | None = None,
) -> WorkspaceRead:
    """Create a workspace and assign caller as owner atomically."""
    ws_id = uuid7()
    mem_id = uuid7()
    factory = get_session_factory()
    effective_user_id = user_id
    if dev_email:
        async with user_session(user_id) as u_session:
            exists = await u_session.scalar(
                text("SELECT 1 FROM app_user WHERE id = :uid"),
                {"uid": user_id},
            )
        if exists is None:
            try:
                async with factory() as session, session.begin():
                    effective_user_id = (
                        await session.execute(
                            text("SELECT upsert_app_user(:uid, :sub, :email, :name)"),
                            {
                                "uid": user_id,
                                "sub": f"dev:{dev_email}",
                                "email": dev_email,
                                "name": dev_email.split("@", 1)[0] or "Dev User",
                            },
                        )
                    ).scalar_one()
            except IntegrityError as exc:
                raise ConflictError(
                    "Email is already linked to another account",
                    code="account_conflict",
                ) from exc

    async with factory() as session, session.begin():
        await session.execute(
            text(
                "SELECT create_workspace_for_user("
                ":wid, :mid, :uid, :name, :url, :vertical, :langs, :tz)"
            ),
            {
                "wid": ws_id,
                "mid": mem_id,
                "uid": effective_user_id,
                "name": body.name,
                "url": body.website_url,
                "vertical": body.vertical,
                "langs": list(body.languages),
                "tz": body.timezone,
            },
        )
    return await get_workspace(ws_id)


async def get_workspace(workspace_id: uuid.UUID) -> WorkspaceRead:
    """Fetch a single workspace inside tenant_session."""
    async with tenant_session(workspace_id) as session:
        row = await session.scalar(select(Workspace).where(Workspace.id == workspace_id))
        if row is None:
            raise NotFoundError("Workspace not found")
        return _to_workspace_read(row)


async def list_members(workspace_id: uuid.UUID) -> list[MemberRead]:
    """List workspace members joined with app_user inside tenant_session."""
    async with tenant_session(workspace_id) as session:
        rows = (
            await session.execute(
                select(Membership, AppUser)
                .join(AppUser, AppUser.id == Membership.user_id)
                .where(Membership.workspace_id == workspace_id)
                .order_by(Membership.created_at.asc())
            )
        ).all()
        return [
            MemberRead(
                user_id=user.id,
                email=user.email,
                name=user.name,
                role=cast(WorkspaceRole, mem.role),
                joined_at=mem.created_at,
            )
            for mem, user in rows
        ]


async def create_invite(
    workspace_id: uuid.UUID,
    invited_by: uuid.UUID,
    body: InviteCreate,
) -> InviteRead:
    """Create a pending invite for an email address in the workspace."""
    email = body.email.strip().lower()
    async with tenant_session(workspace_id) as session:
        existing_member = await session.scalar(
            select(Membership.id)
            .join(AppUser, AppUser.id == Membership.user_id)
            .where(Membership.workspace_id == workspace_id, func.lower(AppUser.email) == email)
        )
        if existing_member is not None:
            raise ConflictError("User is already a member of this workspace")

        invite = Invite(
            id=uuid7(),
            workspace_id=workspace_id,
            email=email,
            role=body.role,
            invited_by=invited_by,
        )
        session.add(invite)
        try:
            await session.flush()
        except IntegrityError as exc:
            raise ConflictError("Invite already exists for this email") from exc
        await session.refresh(invite)
        return InviteRead(
            id=invite.id,
            workspace_id=invite.workspace_id,
            email=invite.email,
            role=cast(WorkspaceRole, invite.role),
            accepted_at=invite.accepted_at,
            created_at=invite.created_at,
        )


async def update_member_role(
    workspace_id: uuid.UUID,
    target_user_id: uuid.UUID,
    body: MemberRoleUpdate,
) -> MemberRead:
    """Update a workspace member's role, enforcing the last-owner guard."""
    async with tenant_session(workspace_id) as session:
        row = (
            await session.execute(
                select(Membership, AppUser)
                .join(AppUser, AppUser.id == Membership.user_id)
                .where(
                    Membership.workspace_id == workspace_id,
                    Membership.user_id == target_user_id,
                )
            )
        ).first()
        if row is None:
            raise NotFoundError("Member not found")

        membership, user = row
        if membership.role == "owner" and body.role != "owner":
            owner_count = (
                await session.scalar(
                    select(func.count(Membership.id)).where(
                        Membership.workspace_id == workspace_id,
                        Membership.role == "owner",
                    )
                )
                or 0
            )
            if owner_count <= 1:
                raise AppError(
                    "Cannot demote the last owner of the workspace",
                    code="last_owner",
                    status_code=400,
                )

        membership.role = body.role
        await session.flush()
        return MemberRead(
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=body.role,
            joined_at=membership.created_at,
        )
