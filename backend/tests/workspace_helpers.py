"""Shared workspace creation helper for database tests (#54)."""

import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import tenant_session
from app.modules.workspaces.models import Workspace


async def ensure_workspace(
    session_factory: async_sessionmaker[AsyncSession],
    workspace_id: uuid.UUID,
) -> None:
    """Create the workspace row (and a test owner) if it does not exist yet."""
    async with tenant_session(workspace_id, session_factory=session_factory) as session:
        if await session.scalar(select(Workspace).where(Workspace.id == workspace_id)) is not None:
            return
    uid = uuid.uuid4()
    async with session_factory() as session, session.begin():
        await session.execute(
            text("SELECT upsert_app_user(:uid, :sub, :email, :name)"),
            {
                "uid": uid,
                "sub": f"test:{uid}",
                "email": f"{uid}@test.local",
                "name": "Test",
            },
        )
        await session.execute(
            text(
                "SELECT create_workspace_for_user("
                ":wid, :mid, :uid, :name, :url, :vertical, :langs, :tz)"
            ),
            {
                "wid": workspace_id,
                "mid": uuid.uuid4(),
                "uid": uid,
                "name": "Test Shop",
                "url": "https://shop.example",
                "vertical": "ecommerce",
                "langs": ["bn", "en"],
                "tz": "Asia/Dhaka",
            },
        )
