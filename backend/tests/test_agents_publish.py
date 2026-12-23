"""Publish and restore tests: one live version, reviewer gate, and audit entries (F5-2)."""

import asyncio
import uuid
from typing import Any

import pytest
from agents_helpers import VERSIONS, agent_config, signed_in_owner
from httpx import AsyncClient
from sqlalchemy import text

from app.core.db import tenant_session, uuid7
from app.modules.agents import service


async def _saved(
    client: AsyncClient, ws_id: uuid.UUID, *, status: str = "ready", approved: bool = False
) -> str:
    """Save a version and set what test runs (F6) and reviewers (F7) will set later."""
    version_id = str((await client.post(VERSIONS, json=agent_config())).json()["id"])
    async with tenant_session(ws_id) as session:
        await session.execute(
            text("UPDATE agent_version SET status = :status WHERE id = :id"),
            {"status": status, "id": version_id},
        )
        if approved:
            await session.execute(
                text(
                    "UPDATE agent_version SET reviewer_approved_by = :by, "
                    "reviewer_approved_at = now() WHERE id = :id"
                ),
                {"by": uuid7(), "id": version_id},
            )
    return version_id


async def _statuses(client: AsyncClient) -> dict[int, str]:
    items = (await client.get(VERSIONS)).json()["items"]
    return {item["version_number"]: item["status"] for item in items}


async def _live_changes(client: AsyncClient) -> list[tuple[str, dict[str, Any]]]:
    logs = (await client.get("/api/v1/audit-logs")).json()["items"]
    return [
        (log["action"], log["details"]) for log in logs if log["action"] != "agent_version.created"
    ]


async def test_publish_then_restore_swaps_the_live_version(database_url: str) -> None:
    async with signed_in_owner(database_url) as (client, ws_id):
        v1, v2 = await _saved(client, ws_id), await _saved(client, ws_id)

        first = await client.post(f"{VERSIONS}/{v1}/publish")
        assert (first.status_code, first.json()["status"]) == (200, "live")
        assert (await client.post(f"{VERSIONS}/{v2}/publish")).status_code == 200
        assert await _statuses(client) == {1: "retired", 2: "live"}

        restored = await client.post(f"{VERSIONS}/{v1}/restore")
        assert restored.status_code == 200
        assert restored.json() == first.json()  # same row, settings, and knowledge release
        assert await _statuses(client) == {1: "live", 2: "retired"}

        assert await _live_changes(client) == [
            ("agent_version.restored", {"version_number": 1, "replaced_version_number": 2}),
            ("agent_version.published", {"version_number": 2, "replaced_version_number": 1}),
            ("agent_version.published", {"version_number": 1, "replaced_version_number": None}),
        ]


@pytest.mark.parametrize(
    ("status", "action", "code"),
    [
        ("draft", "publish", "version_not_ready"),
        ("not_ready", "publish", "version_not_ready"),
        ("needs_fixes", "publish", "version_not_ready"),
        ("retired", "publish", "version_not_ready"),
        ("draft", "restore", "version_not_retired"),
        ("ready", "restore", "version_not_retired"),
    ],
)
async def test_wrong_status_is_refused_and_live_version_stays(
    database_url: str, status: str, action: str, code: str
) -> None:
    async with signed_in_owner(database_url) as (client, ws_id):
        live = await _saved(client, ws_id)
        await client.post(f"{VERSIONS}/{live}/publish")
        other = await _saved(client, ws_id, status=status)

        res = await client.post(f"{VERSIONS}/{other}/{action}")
        assert (res.status_code, res.json()["code"]) == (409, code)
        assert await _statuses(client) == {1: "live", 2: status}
        assert len(await _live_changes(client)) == 1


@pytest.mark.parametrize("vertical", ["bank", "islamic"])
@pytest.mark.parametrize(("status", "action"), [("ready", "publish"), ("retired", "restore")])
async def test_reviewed_verticals_need_an_approval(
    database_url: str, vertical: str, status: str, action: str
) -> None:
    async with signed_in_owner(database_url, vertical=vertical) as (client, ws_id):
        unapproved = await _saved(client, ws_id, status=status)
        res = await client.post(f"{VERSIONS}/{unapproved}/{action}")
        assert (res.status_code, res.json()["code"]) == (409, "reviewer_approval_required")
        assert await _statuses(client) == {1: status}

        approved = await _saved(client, ws_id, status=status, approved=True)
        assert (await client.post(f"{VERSIONS}/{approved}/{action}")).status_code == 200


@pytest.mark.parametrize("has_live", [True, False])
async def test_publishing_at_the_same_time_leaves_one_live_version(
    database_url: str, has_live: bool
) -> None:
    async with signed_in_owner(database_url) as (client, ws_id):
        if has_live:
            await client.post(f"{VERSIONS}/{await _saved(client, ws_id)}/publish")
        ids = [await _saved(client, ws_id) for _ in range(4)]
        before = len(await _live_changes(client))

        results = await asyncio.gather(*(client.post(f"{VERSIONS}/{i}/publish") for i in ids))
        assert {r.status_code for r in results} <= {200, 409}
        published = [r for r in results if r.status_code == 200]
        assert published
        assert list((await _statuses(client)).values()).count("live") == 1
        assert len(await _live_changes(client)) == before + len(published)


async def test_double_click_publishes_once(database_url: str) -> None:
    async with signed_in_owner(database_url) as (client, ws_id):
        version_id = await _saved(client, ws_id)
        results = await asyncio.gather(
            *(client.post(f"{VERSIONS}/{version_id}/publish") for _ in range(3))
        )
        assert sorted(r.status_code for r in results) == [200, 409, 409]
        assert len(await _live_changes(client)) == 1


async def test_second_publish_loses_when_the_first_is_not_saved_yet(database_url: str) -> None:
    """Hold one publish open so the overlap is certain, not a matter of timing."""
    async with signed_in_owner(database_url) as (client, ws_id):
        v1, v2 = await _saved(client, ws_id), await _saved(client, ws_id)
        async with tenant_session(ws_id) as session:
            await session.execute(
                text("UPDATE agent_version SET status = 'live' WHERE id = :id"), {"id": v1}
            )
            second = asyncio.create_task(client.post(f"{VERSIONS}/{v2}/publish"))
            await asyncio.sleep(0.5)
            assert not second.done()
        res = await second
        assert (res.status_code, res.json()["code"]) == (409, "live_version_changed")
        assert await _statuses(client) == {1: "live", 2: "ready"}


async def test_other_workspace_cannot_publish_or_restore(database_url: str) -> None:
    async with (
        signed_in_owner(database_url) as (client_a, ws_a),
        signed_in_owner(database_url) as (client_b, _),
    ):
        ready = await _saved(client_a, ws_a)
        retired = await _saved(client_a, ws_a, status="retired")
        assert (await client_b.post(f"{VERSIONS}/{ready}/publish")).status_code == 404
        assert (await client_b.post(f"{VERSIONS}/{retired}/restore")).status_code == 404
        assert await _statuses(client_a) == {1: "ready", 2: "retired"}


async def test_live_version_stays_when_the_audit_entry_fails(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("audit write failed")

    async with signed_in_owner(database_url) as (client, ws_id):
        v1, v2 = await _saved(client, ws_id), await _saved(client, ws_id)
        await client.post(f"{VERSIONS}/{v1}/publish")
        monkeypatch.setattr(service, "record_audit_event", _broken)
        with pytest.raises(RuntimeError):
            await client.post(f"{VERSIONS}/{v2}/publish")
        assert await _statuses(client) == {1: "live", 2: "ready"}


async def test_chat_release_follows_the_live_version(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with (
        signed_in_owner(database_url) as (client, ws_id),
        signed_in_owner(database_url, vertical="bank") as (_, other_ws),
    ):
        v1 = await _saved(client, ws_id)
        monkeypatch.setattr(service, "current_knowledge_release", lambda _ws: 2)
        v2 = await _saved(client, ws_id)
        monkeypatch.setattr(service, "current_knowledge_release", lambda _ws: 9)

        initial = await service.live_agent_policy(ws_id)
        assert initial.knowledge_release == 9  # nothing is live yet
        assert initial.vertical == "ecommerce"
        assert len(initial.rules) > 0

        for version_id, action, release in (
            (v1, "publish", 1),
            (v2, "publish", 2),
            (v1, "restore", 1),
        ):
            res = await client.post(f"{VERSIONS}/{version_id}/{action}")
            assert res.status_code == 200
            policy = await service.live_agent_policy(ws_id)
            assert policy.knowledge_release == release
            assert policy.vertical == "ecommerce"

        other_policy = await service.live_agent_policy(other_ws)
        assert other_policy.knowledge_release == 9  # not the first workspace's
        assert other_policy.vertical == "bank"
