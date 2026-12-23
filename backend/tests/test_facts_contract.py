"""Contract, role, and isolation tests for the F3 facts and knowledge release skeleton."""

import uuid

import pytest
from agents_helpers import signed_in_owner
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.core.db import get_session_factory, tenant_session, uuid7
from app.main import create_app
from app.modules.facts.example_data import FACT_60_ID, FACT_80_ID, FACT_HOURS_ID, PDF_ID, WEBSITE_ID
from app.modules.facts.models import ExtractedFact, KnowledgeRelease
from app.modules.facts.service import list_released_facts
from app.modules.sources.models import KnowledgeChunk, Source

API = "/api/v1"
READ_PATHS = (
    "/facts",
    "/facts/missing",
    f"/facts/{FACT_60_ID}/history",
    f"/knowledge/sources/{PDF_ID}",
    "/knowledge/releases/next",
)
REVIEW_PATHS = (
    f"/facts/{FACT_60_ID}/reject",
    f"/knowledge/sources/{PDF_ID}/approve",
    f"/knowledge/sources/{PDF_ID}/reject",
)


def _client(role: str | None = None) -> TestClient:
    client = TestClient(
        create_app(Settings(app_env="local", dev_login_enabled=True, session_secret="test-secret"))
    )
    if role is not None:
        res = client.post(
            f"{API}/auth/dev-login",
            json={
                "email": f"{role}@example.com",
                "workspace_id": str(uuid.uuid4()),
                "role": role,
            },
        )
        assert res.status_code == 200
        client.headers["X-CSRF-Token"] = client.cookies["kothok_csrf"]
    return client


def test_facts_routes_require_a_session() -> None:
    client = _client()
    for path in READ_PATHS:
        assert client.get(f"{API}{path}").status_code == 401, path
    for path in (*REVIEW_PATHS, f"/knowledge/sources/{PDF_ID}/extract", "/knowledge/releases"):
        assert client.post(f"{API}{path}").status_code == 401, path
    assert client.patch(f"{API}/facts/{FACT_60_ID}", json={"value": "60"}).status_code == 401


def test_every_member_can_read_but_only_the_right_role_decides() -> None:
    for role in ("owner", "reviewer", "staff"):
        client = _client(role)
        assert all(client.get(f"{API}{path}").status_code == 200 for path in READ_PATHS)

        review = 403 if role == "staff" else 200
        assert all(client.post(f"{API}{path}").status_code == review for path in REVIEW_PATHS)
        edit = client.patch(f"{API}/facts/{FACT_60_ID}", json={"name": "Delivery fee"})
        assert edit.status_code == review
        extract = client.post(f"{API}/knowledge/sources/{PDF_ID}/extract")
        assert extract.status_code == (403 if role == "reviewer" else 202)
        release = client.post(f"{API}/knowledge/releases")
        assert release.status_code == (201 if role == "owner" else 403)


def test_facts_can_be_filtered_and_paged() -> None:
    client = _client("staff")

    def ids(**params: str | int | bool) -> tuple[list[str], int]:
        body = client.get(f"{API}/facts", params=params).json()
        return [item["id"] for item in body["items"]], body["total"]

    assert ids(status="approved") == ([str(FACT_HOURS_ID)], 1)
    assert ids(source_id=str(PDF_ID)) == ([str(FACT_60_ID)], 1)
    assert ids(conflicts_only=True) == ([str(FACT_60_ID), str(FACT_80_ID)], 2)
    assert ids(limit=1, offset=1) == ([str(FACT_80_ID)], 3)


def test_review_actions_follow_the_contract() -> None:
    client = _client("reviewer")
    fact = f"{API}/facts/{FACT_60_ID}"

    conflict = client.post(f"{fact}/approve")
    assert (conflict.status_code, conflict.json()["code"]) == (409, "fact_conflict")
    approved = client.post(f"{fact}/approve", json={"replace_others": True}).json()
    assert (approved["review_status"], approved["conflicts_with"]) == ("approved", [])
    assert approved["reviewed_by"] is not None

    # A fact that customers already use leaves with the next release.
    released = client.post(f"{API}/facts/{FACT_HOURS_ID}/reject").json()
    assert (released["review_status"], released["leaves_next_release"]) == ("approved", True)
    text = client.post(f"{API}/knowledge/sources/{WEBSITE_ID}/reject").json()
    assert (text["review_status"], text["leaves_next_release"]) == ("approved", True)

    for path in (f"/facts/{uuid.uuid4()}/reject", f"/knowledge/sources/{uuid.uuid4()}/reject"):
        assert client.post(f"{API}{path}").status_code == 404


def test_an_edit_never_leaves_an_old_price_behind() -> None:
    client = _client("reviewer")
    fact = f"{API}/facts/{FACT_60_ID}"

    for body, missing in (
        ({"value": "65 BDT"}, ["value_bn", "price_bdt"]),
        ({"price_bdt": 65}, ["value", "value_bn"]),
        ({"value": "65 BDT", "price_bdt": 65}, ["value_bn"]),
    ):
        res = client.patch(fact, json=body)
        assert (res.status_code, res.json()["code"]) == (422, "amount_fields_required")
        assert res.json()["details"] == {"missing": missing}

    # Null clears a field on purpose.
    res = client.patch(fact, json={"value": "65 BDT", "value_bn": None, "price_bdt": 65})
    edited = res.json()
    assert res.status_code == 200
    assert (edited["value"], edited["value_bn"], edited["price_bdt"]) == ("65 BDT", None, 65)
    assert (edited["id"], edited["replaces_id"]) == (str(FACT_60_ID), None)


def test_editing_a_released_fact_makes_a_new_one() -> None:
    client = _client("owner")
    edited = client.patch(f"{API}/facts/{FACT_HOURS_ID}", json={"value": "9 AM to 8 PM"}).json()

    assert edited["id"] != str(FACT_HOURS_ID)
    assert edited["replaces_id"] == str(FACT_HOURS_ID)
    assert (edited["review_status"], edited["in_use"]) == ("pending", False)


def test_release_preview_matches_the_example_shop() -> None:
    client = _client("staff")
    preview = client.get(f"{API}/knowledge/releases/next").json()
    website = client.get(f"{API}/facts", params={"source_id": str(WEBSITE_ID)}).json()["items"]

    # Only the website text is approved, so only its facts and parts count.
    assert preview["pending_facts"] == sum(f["review_status"] == "pending" for f in website)
    assert [part["source_id"] for part in preview["held_back"]] == [str(WEBSITE_ID)]


@pytest.mark.parametrize(
    "body",
    [{}, {"value": None}, {"value": "  "}, {"value": "x" * 1001}, {"price_bdt": -1}, {"id": "x"}],
)
def test_a_bad_edit_is_rejected(body: dict[str, object]) -> None:
    res = _client("owner").patch(f"{API}/facts/{FACT_60_ID}", json=body)
    assert res.status_code == 422


async def test_example_facts_never_reach_the_answer_engine() -> None:
    assert await list_released_facts(uuid7(), 1, ["charge", "hours"]) == []


async def test_facts_and_releases_are_isolated_and_releases_never_change(
    database_url: str,
) -> None:
    async with (
        signed_in_owner(database_url) as (_, ws_a),
        signed_in_owner(database_url) as (_, ws_b),
    ):
        source_id, chunk_id, fact_id = uuid7(), uuid7(), uuid7()
        async with tenant_session(ws_a) as session:
            session.add(Source(id=source_id, workspace_id=ws_a, kind="manual", title="Note"))
            await session.flush()
            session.add(
                KnowledgeChunk(id=chunk_id, workspace_id=ws_a, source_id=source_id, content="60")
            )
            await session.flush()
            session.add_all(
                [
                    ExtractedFact(
                        id=fact_id,
                        workspace_id=ws_a,
                        source_id=source_id,
                        chunk_id=chunk_id,
                        kind="charge",
                        fact_key="delivery_charge",
                        name="Delivery charge",
                        value="60 BDT",
                        snippet="60",
                        extracted_value="60 BDT",
                    ),
                    KnowledgeRelease(workspace_id=ws_a, number=1, created_by=uuid7()),
                ]
            )

        async with tenant_session(ws_b) as session:
            assert (await session.scalars(select(ExtractedFact))).all() == []
            assert (await session.scalars(select(KnowledgeRelease))).all() == []
            changed = update(ExtractedFact).values(value="0").returning(ExtractedFact.id)
            assert (await session.scalars(changed)).all() == []
        with pytest.raises(DBAPIError, match="row-level security"):
            async with tenant_session(ws_b) as session:
                session.add(KnowledgeRelease(workspace_id=ws_a, number=2, created_by=uuid7()))
        async with get_session_factory()() as session, session.begin():
            assert (await session.scalars(select(ExtractedFact))).all() == []

        for stmt in (update(KnowledgeRelease).values(number=9), delete(KnowledgeRelease)):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with tenant_session(ws_a) as session:
                    await session.execute(stmt)

        # Deleting a source also deletes its text parts and facts.
        async with tenant_session(ws_a) as session:
            await session.execute(delete(Source).where(Source.id == source_id))
            assert (await session.scalars(select(ExtractedFact))).all() == []
