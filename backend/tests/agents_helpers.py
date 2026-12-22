"""Shared helpers for agent version tests: a signed-in owner and a valid configuration."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.db import uuid7
from app.main import create_app
from app.modules.auth.oauth import GoogleUserInfo
from app.modules.auth.service import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    upsert_app_user_and_create_session,
)

VERSIONS = "/api/v1/agents/versions"


@asynccontextmanager
async def signed_in_owner(
    database_url: str, *, vertical: str = "ecommerce", languages: tuple[str, ...] = ("bn", "en")
) -> AsyncIterator[tuple[AsyncClient, uuid.UUID]]:
    """Sign in a new owner whose active workspace has the given vertical."""
    token = await upsert_app_user_and_create_session(
        GoogleUserInfo(sub=f"sub-{uuid7()}", email=f"owner-{uuid7()}@shop.bd", name="Owner")
    )
    app = create_app(
        Settings(app_env="ci", session_secret="test-secret", database_url=database_url)
    )
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE_NAME: token, CSRF_COOKIE_NAME: "csrf"},
        headers={"X-CSRF-Token": "csrf"},
    ) as client:
        created = await client.post(
            "/api/v1/workspaces",
            json={
                "name": "Dhaka Books",
                "website_url": "https://dhakabooks.example",
                "vertical": vertical,
                "languages": list(languages),
            },
        )
        assert created.status_code == 201
        ws_id = created.json()["id"]
        switched = await client.post("/api/v1/auth/switch-workspace", json={"workspace_id": ws_id})
        assert switched.status_code == 200
        yield client, uuid.UUID(ws_id)


def agent_config(name: str = "Shop Bot") -> dict[str, Any]:
    return {
        "name": name,
        "tone": "friendly",
        "voice": "bn-BD-default",
        "greeting": "Hi, I am an AI assistant.",
        "languages": ["bn", "mixed"],
    }
