"""Pydantic schemas for auth endpoints."""

import uuid
from typing import Literal

from pydantic import BaseModel

DEFAULT_DEV_WORKSPACE_ID = uuid.UUID("0193a000-0000-7000-8000-000000000001")
WorkspaceRole = Literal["owner", "staff", "reviewer"]


class DevLoginRequest(BaseModel):
    """Request body for local dev-only sign-in."""

    email: str = "owner@demo.local"
    workspace_id: uuid.UUID = DEFAULT_DEV_WORKSPACE_ID
    role: WorkspaceRole = "owner"


class AuthUserResponse(BaseModel):
    """Authenticated user and active workspace context."""

    user_id: uuid.UUID
    email: str
    workspace_id: uuid.UUID | None = None
    role: str | None = None


class WorkspaceUser(AuthUserResponse):
    """Authenticated user guaranteed to have an active workspace and role."""

    workspace_id: uuid.UUID
    role: str


class SwitchWorkspaceRequest(BaseModel):
    """Request body to switch active workspace."""

    workspace_id: uuid.UUID
