"""API, isolation, and immutability tests for saved agent versions and audit_log (F5-2)."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings, get_settings
from app.core.db import get_engine, get_session_factory, tenant_session, uuid7
from app.main import create_app
from app.modules.agents import service
from app.modules.auth.oauth import GoogleUserInfo
from app.modules.auth.service import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    upsert_app_user_and_create_session,
)

VERSIONS = "/api/v1/agents/versions"


@pytest.fixture
async def database_url(
    test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[str]:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    caches = (get_settings, get_engine, get_session_factory)
    for cache in caches:
        cache.cache_clear()
    yield test_database_url
    await get_engine().dispose()
    for cache in caches:
        cache.cache_clear()


@asynccontextmanager
async def _owner(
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


def _config(name: str = "Shop Bot") -> dict[str, Any]:
    return {
        "name": name,
        "tone": "friendly",
        "voice": "bn-BD-default",
        "greeting": "Hi, I am an AI assistant.",
        "languages": ["bn", "mixed"],
    }


async def test_each_save_adds_a_version_and_an_audit_entry(database_url: str) -> None:
    async with _owner(database_url) as (client, ws_id):
        first = await client.post("/api/v1/agents/generate", json={})
        assert first.status_code == 201
        assert first.json()["version_number"] == 1
        assert first.json()["name"] == "Dhaka Books Assistant"
        assert "ভার্চুয়াল" in first.json()["greeting"]

        second = await client.post(VERSIONS, json=_config())
        assert second.status_code == 201
        body = second.json()
        assert (body["version_number"], body["status"]) == (2, "draft")
        assert body["workspace_id"] == str(ws_id)
        assert body["knowledge_release"] == 1
        assert body["config_snapshot"] == {"vertical": "ecommerce", **_config()}

        listed = (await client.get(VERSIONS)).json()["items"]
        assert [v["version_number"] for v in listed] == [2, 1]
        assert listed[1] == first.json()
        assert (await client.get(f"{VERSIONS}/{body['id']}")).json() == body

        logs = (await client.get("/api/v1/audit-logs")).json()["items"]
        assert [log["entity_id"] for log in logs] == [body["id"], first.json()["id"]]
        assert logs[0]["action"] == "agent_version.created"
        assert logs[0]["actor_id"] == body["created_by"]
        assert logs[0]["actor_role"] == "owner"

        other = await client.get("/api/v1/audit-logs", params={"entity_type": "extracted_fact"})
        assert other.json()["items"] == []


async def test_version_takes_the_workspace_vertical_and_language(database_url: str) -> None:
    async with _owner(database_url, vertical="bank", languages=("en",)) as (client, _):
        body = (await client.post("/api/v1/agents/generate", json={})).json()
        assert body["vertical"] == "bank"
        assert body["config_snapshot"]["vertical"] == "bank"
        assert body["languages"] == ["en"]
        assert "virtual assistant" in body["greeting"]


async def test_saves_at_the_same_time_get_different_numbers(database_url: str) -> None:
    async with _owner(database_url) as (client, _):
        results = await asyncio.gather(
            *(client.post(VERSIONS, json=_config(f"Bot {i}")) for i in range(5))
        )
        assert [r.status_code for r in results] == [201] * 5
        assert sorted(r.json()["version_number"] for r in results) == [1, 2, 3, 4, 5]


async def test_other_workspace_cannot_see_versions_or_audit_log(database_url: str) -> None:
    async with _owner(database_url) as (client_a, ws_a), _owner(database_url) as (client_b, ws_b):
        version_id = (await client_a.post(VERSIONS, json=_config())).json()["id"]

        assert (await client_b.get(VERSIONS)).json()["items"] == []
        assert (await client_b.get(f"{VERSIONS}/{version_id}")).status_code == 404
        assert (await client_b.get("/api/v1/audit-logs")).json()["items"] == []

        # The database hides the rows even when the query has no workspace filter.
        for table in ("agent_version", "audit_log"):
            async with tenant_session(ws_b) as session:
                assert await session.scalar(text(f"SELECT count(*) FROM {table}")) == 0
            async with tenant_session(ws_a) as session:
                assert await session.scalar(text(f"SELECT count(*) FROM {table}")) == 1


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE agent_version SET greeting = 'changed'",
        "UPDATE agent_version SET config_snapshot = '{}'",
        "UPDATE agent_version SET knowledge_release = 99",
        "DELETE FROM agent_version",
        "UPDATE audit_log SET action = 'changed'",
        "DELETE FROM audit_log",
    ],
)
async def test_database_refuses_to_change_history(database_url: str, statement: str) -> None:
    async with _owner(database_url) as (client, ws_id):
        await client.post(VERSIONS, json=_config())
        with pytest.raises(DBAPIError, match="permission denied"):
            async with tenant_session(ws_id) as session:
                await session.execute(text(statement))


async def test_database_allows_only_one_live_version(database_url: str) -> None:
    async with _owner(database_url) as (client, ws_id):
        await client.post(VERSIONS, json=_config())
        await client.post(VERSIONS, json=_config())
        with pytest.raises(DBAPIError, match="uq_agent_version_ws_live"):
            async with tenant_session(ws_id) as session:
                await session.execute(text("UPDATE agent_version SET status = 'live'"))


async def test_version_is_not_saved_when_the_audit_entry_fails(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("audit write failed")

    async with _owner(database_url) as (client, _):
        monkeypatch.setattr(service, "record_audit_event", _broken)
        with pytest.raises(RuntimeError):
            await client.post(VERSIONS, json=_config())
        assert (await client.get(VERSIONS)).json()["items"] == []
