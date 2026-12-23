"""Tests for manual notes and vocabulary terms (F2-6): API, job, roles, and isolation."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select, text

from app.core.config import Settings
from app.core.db import tenant_session
from app.core.queue import FakeQueue
from app.main import create_app
from app.modules.sources.jobs import chunk_source_job
from app.modules.sources.models import KnowledgeChunk, SourcePage
from app.modules.sources.router import get_job_queue
from app.modules.sources.schemas import SourceManualCreate, VocabularyCreate
from app.modules.sources.service import QUEUE_FAILURE_REASON, _session_factory_for_url
from app.modules.workspaces.models import Workspace

MANUAL = "/api/v1/sources/manual"
VOCAB = "/api/v1/vocabulary"
NOTE = {"title": "Return policy", "content": "# Return policy\nপণ্য ৭ দিনের মধ্যে ফেরত দেওয়া যায়।"}


@asynccontextmanager
async def _signed_in(
    database_url: str, queue: FakeQueue, workspace_id: uuid.UUID, role: str = "owner"
) -> AsyncIterator[AsyncClient]:
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        if await session.scalar(select(Workspace).where(Workspace.id == workspace_id)) is None:
            uid = uuid.uuid4()
            async with factory() as ws_session, ws_session.begin():
                await ws_session.execute(
                    text("SELECT upsert_app_user(:uid, :sub, :email, :name)"),
                    {
                        "uid": uid,
                        "sub": f"test:{uid}",
                        "email": f"{uid}@test.local",
                        "name": "Test",
                    },
                )
                await ws_session.execute(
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
    app = create_app(
        Settings(
            app_env="local",
            database_url=database_url,
            dev_login_enabled=True,
            session_secret="test-secret",
        )
    )
    app.dependency_overrides[get_job_queue] = lambda: queue
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/auth/dev-login",
            json={"email": f"{role}@example.com", "workspace_id": str(workspace_id), "role": role},
        )
        assert res.status_code == 200
        client.headers["X-CSRF-Token"] = client.cookies["kothok_csrf"]
        yield client


@pytest.fixture
async def db_url(test_database_url: str) -> AsyncIterator[str]:
    yield test_database_url
    await _session_factory_for_url(test_database_url).kw["bind"].dispose()
    _session_factory_for_url.cache_clear()


async def test_manual_note_is_saved_queued_and_chunked_for_review(db_url: str) -> None:
    ws_id, queue = uuid.uuid4(), FakeQueue()
    async with _signed_in(db_url, queue, ws_id) as client:
        res = await client.post(MANUAL, json=NOTE)
        assert res.status_code == 201
        note = res.json()
        assert (note["kind"], note["status"], note["page_count"]) == ("manual", "pending", 1)
        assert queue.jobs == [
            ("chunk_source_job", (str(ws_id), note["id"]), note["id"], "ingest"),
        ]

        await chunk_source_job({"job_try": 1}, ws_id, note["id"], database_url=db_url)
        done = (await client.get(f"/api/v1/sources/{note['id']}")).json()
        assert (done["status"], done["page_count"]) == ("done", 1)

        factory = _session_factory_for_url(db_url)
        in_note = KnowledgeChunk.source_id == uuid.UUID(note["id"])
        async with tenant_session(ws_id, session_factory=factory) as session:
            chunks = (await session.scalars(select(KnowledgeChunk).where(in_note))).all()
        assert chunks
        assert "৭ দিনের" in " ".join(c.content for c in chunks)
        assert {c.review_status for c in chunks} == {"pending"}

        # Deleting the note removes its page and chunks (FR-2.11).
        assert (await client.delete(f"/api/v1/sources/{note['id']}")).status_code == 204
        async with tenant_session(ws_id, session_factory=factory) as session:
            assert (await session.scalars(select(KnowledgeChunk).where(in_note))).all() == []
            assert (await session.scalars(select(SourcePage))).all() == []


async def test_note_title_reaches_its_chunks(db_url: str) -> None:
    ws_id = uuid.uuid4()
    body = {"title": "Delivery charge inside Dhaka", "content": "60 taka. It takes 2 days."}
    async with _signed_in(db_url, FakeQueue(), ws_id) as client:
        note_id = (await client.post(MANUAL, json=body)).json()["id"]
    await chunk_source_job({"job_try": 1}, ws_id, note_id, database_url=db_url)

    factory = _session_factory_for_url(db_url)
    async with tenant_session(ws_id, session_factory=factory) as session:
        [chunk] = (await session.scalars(select(KnowledgeChunk))).all()
    assert chunk.content == "Delivery charge inside Dhaka\n60 taka. It takes 2 days."
    assert chunk.heading_path == "Delivery charge inside Dhaka"


async def test_manual_note_is_failed_when_the_queue_is_down(db_url: str) -> None:
    queue = FakeQueue()
    queue.fail = True
    async with _signed_in(db_url, queue, uuid.uuid4()) as client:
        res = await client.post(MANUAL, json=NOTE)
        assert res.status_code == 201
        assert (res.json()["status"], res.json()["error_reason"]) == (
            "failed",
            QUEUE_FAILURE_REASON,
        )


async def test_vocabulary_add_list_duplicate_and_delete(db_url: str) -> None:
    async with _signed_in(db_url, FakeQueue(), uuid.uuid4()) as client:
        body = {"term": " bKash ", "variants": ["বিকাশ", "b-kash", "B-Kash"], "pronunciation": None}
        res = await client.post(VOCAB, json=body)
        assert res.status_code == 201
        term = res.json()
        assert term["term"] == "bKash"
        assert term["variants"] == ["বিকাশ", "b-kash"]

        again = await client.post(VOCAB, json={"term": "BKASH"})
        assert again.status_code == 409
        assert again.json()["code"] == "vocabulary_term_exists"

        assert (await client.post(VOCAB, json={"term": "Aarong"})).status_code == 201
        listed = (await client.get(VOCAB)).json()["items"]
        assert [t["term"] for t in listed] == ["Aarong", "bKash"]

        assert (await client.delete(f"{VOCAB}/{term['id']}")).status_code == 204
        assert (await client.delete(f"{VOCAB}/{term['id']}")).status_code == 404


async def test_same_term_added_twice_at_once_is_saved_once(db_url: str) -> None:
    async with _signed_in(db_url, FakeQueue(), uuid.uuid4()) as client:
        results = await asyncio.gather(
            *(client.post(VOCAB, json={"term": "Nagad"}) for _ in range(4))
        )
        assert sorted(r.status_code for r in results) == [201, 409, 409, 409]


async def test_reviewer_can_read_but_not_change(db_url: str) -> None:
    async with _signed_in(db_url, FakeQueue(), uuid.uuid4(), role="reviewer") as client:
        assert (await client.get(VOCAB)).status_code == 200
        assert (await client.post(MANUAL, json=NOTE)).status_code == 403
        assert (await client.post(VOCAB, json={"term": "bKash"})).status_code == 403
        assert (await client.delete(f"{VOCAB}/{uuid.uuid4()}")).status_code == 403


async def test_vocabulary_is_isolated_between_workspaces(db_url: str) -> None:
    ws_x, ws_y = uuid.uuid4(), uuid.uuid4()
    async with (
        _signed_in(db_url, FakeQueue(), ws_x) as x,
        _signed_in(db_url, FakeQueue(), ws_y) as y,
    ):
        term_id = (await x.post(VOCAB, json={"term": "bKash"})).json()["id"]
        note_id = (await x.post(MANUAL, json=NOTE)).json()["id"]

        assert (await y.get(VOCAB)).json()["items"] == []
        assert (await y.delete(f"{VOCAB}/{term_id}")).status_code == 404
        assert (await y.get(f"/api/v1/sources/{note_id}")).status_code == 404
        # The same term is allowed in another workspace.
        assert (await y.post(VOCAB, json={"term": "bKash"})).status_code == 201

    # The database itself hides the rows, even from a query without a filter.
    factory = _session_factory_for_url(db_url)
    async with tenant_session(ws_y, session_factory=factory) as session:
        owners = (await session.scalars(text("SELECT workspace_id FROM vocabulary_term"))).all()
        assert set(owners) == {ws_y}


def test_text_is_cleaned_before_the_length_check() -> None:
    # U+09DF becomes two characters in NFC, so 120 of them no longer fit in 120.
    with pytest.raises(ValidationError):
        VocabularyCreate(term="\u09df" * 120)
    assert VocabularyCreate(term="\u09df" * 60).term == "\u09af\u09bc" * 60
    assert SourceManualCreate(title="Hours", content="Open\x00 9-5").content == "Open 9-5"


@pytest.mark.parametrize(
    "body",
    [
        {"term": "   "},
        {"term": "a" * 121},
        {"term": "a", "variants": [""]},
        {"term": "a", "variants": [str(i) for i in range(21)]},
        {"term": "a", "pronunciation": "p" * 201},
        {"term": "a", "workspace_id": str(uuid.uuid4())},
    ],
)
def test_bad_vocabulary_is_rejected(body: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        VocabularyCreate.model_validate(body)


@pytest.mark.parametrize(
    "body",
    [
        {"title": " ", "content": "Open 9-5"},
        {"title": "Hours", "content": " \n "},
        {"title": "Hours", "content": "a" * 50_001},
    ],
)
def test_bad_note_is_rejected(body: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        SourceManualCreate.model_validate(body)
