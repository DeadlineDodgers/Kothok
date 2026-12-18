"""Pydantic schemas for workspaces, memberships, and invites (F1-1)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.auth.schemas import WorkspaceRole

Vertical = Literal["ecommerce", "bank", "islamic"]
Language = Literal["bn", "en"]


def _default_languages() -> list[Language]:
    return ["bn", "en"]


class WorkspaceCreate(BaseModel):
    """Request body to create a workspace (FR-1.03)."""

    name: str = Field(min_length=1, max_length=120)
    website_url: str = Field(min_length=1, max_length=500)
    vertical: Vertical
    languages: list[Language] = Field(default_factory=_default_languages)
    timezone: str = "Asia/Dhaka"


class WorkspaceRead(BaseModel):
    """Workspace details returned by the API."""

    id: uuid.UUID
    name: str
    website_url: str
    vertical: Vertical
    languages: list[Language]
    timezone: str
    created_at: datetime


class MemberRead(BaseModel):
    """Workspace member summary."""

    user_id: uuid.UUID
    email: str
    name: str
    role: WorkspaceRole
    joined_at: datetime


class InviteCreate(BaseModel):
    """Request body to invite a teammate by email (FR-1.05)."""

    email: str = Field(min_length=3, max_length=255)
    role: WorkspaceRole = "staff"


class InviteRead(BaseModel):
    """Pending or accepted workspace invite."""

    id: uuid.UUID
    workspace_id: uuid.UUID
    email: str
    role: WorkspaceRole
    accepted_at: datetime | None = None
    created_at: datetime


class MemberRoleUpdate(BaseModel):
    """Request body to change a member's role (FR-1.05)."""

    role: WorkspaceRole
