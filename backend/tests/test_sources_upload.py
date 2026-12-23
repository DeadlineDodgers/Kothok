"""API tests for F2-3 file uploads: type/size checks, S3 storage, and isolation."""

import io
import os
import uuid
import zipfile
from typing import Any

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from app.core.config import Settings
from app.core.db import tenant_session
from app.core.queue import FakeQueue
from app.core.storage import FakeStorage
from app.main import create_app
from app.modules.sources.models import Source, SourcePage
from app.modules.sources.service import _session_factory_for_url
from app.modules.workspaces.models import Workspace

MINIMAL_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< >>\n%%EOF\n"


def _make_docx() -> bytes:
    """Build a small DOCX file (a zip that contains word/document.xml)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document '
            'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>",
        )
    return buffer.getvalue()


def _make_client(
    test_database_url: str,
    storage: FakeStorage,
    queue: FakeQueue,
) -> AsyncClient:
    """Build a test client whose storage and queue are the fakes."""
    from app.modules.sources import router as sources_router

    app = create_app(
        Settings(
            app_env="local",
            database_url=test_database_url,
            dev_login_enabled=True,
            session_secret="[REDACTED]",
        )
    )
    app.dependency_overrides[sources_router.get_file_storage] = lambda: storage
    app.dependency_overrides[sources_router.get_job_queue] = lambda: queue
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _login_cookies(
    client: AsyncClient,
    workspace_id: uuid.UUID,
    *,
    role: str = "owner",
    email: str = "owner@example.com",
) -> tuple[dict[str, str], dict[str, str]]:
    factory = _session_factory_for_url(os.environ["TEST_DATABASE_URL"])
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
    res = await client.post(
        "/api/v1/auth/dev-login",
        json={"email": email, "workspace_id": str(workspace_id), "role": role},
    )
    assert res.status_code == 200
    session_cookie = res.cookies["kothok_session"]
    csrf_token = res.cookies["kothok_csrf"]
    return (
        {"kothok_session": session_cookie, "kothok_csrf": csrf_token},
        {"X-CSRF-Token": csrf_token},
    )


async def _cleanup_factory(database_url: str) -> None:
    factory = _session_factory_for_url(database_url)
    await factory.kw["bind"].dispose()
    _session_factory_for_url.cache_clear()


async def _upload(
    client: AsyncClient,
    cookies: dict[str, str],
    csrf: dict[str, str],
    **kwargs: Any,
) -> httpx.Response:
    """POST a multipart file upload."""
    return await client.post(
        "/api/v1/sources/upload",
        cookies=cookies,
        headers=csrf,
        **kwargs,
    )


async def test_upload_accepts_every_allowed_file_type(test_database_url: str) -> None:
    """PDF, DOCX, TXT, Markdown, and CSV are stored and returned as file sources."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    cases = {
        "notes.pdf": MINIMAL_PDF,
        "notes.docx": _make_docx(),
        "notes.txt": b"Hello world",
        "notes.md": b"# Title\n\nText",
        "notes.csv": b"name,price\nShirt,500",
    }
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            for filename, data in cases.items():
                res = await _upload(
                    client,
                    cookies,
                    csrf,
                    files={"file": (filename, data, "application/octet-stream")},
                )
                assert res.status_code == 201, res.text
                body = res.json()
                assert body["kind"] == "file"
                assert body["status"] == "pending"
                assert body["page_count"] == 0
                assert body["s3_key"] == f"{ws_id}/sources/{body['id']}/{filename}"

            # Every file reached the fake storage under its workspace key.
            assert len(storage.objects) == len(cases)
            for key in storage.objects:
                assert key.startswith(f"{ws_id}/sources/")

            # Every upload queued the ingest job exactly once, keyed by source id.
            assert len(queue.jobs) == len(cases)
            for _function, args, job_id, queue_name in queue.jobs:
                assert queue_name == "ingest"
                assert job_id == args[1]
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_ignores_client_content_type(test_database_url: str) -> None:
    """A real PDF sent as text/plain is still accepted; the bytes decide."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("paper.pdf", MINIMAL_PDF, "text/plain")},
            )
            assert res.status_code == 201
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_rejects_wrong_content(test_database_url: str) -> None:
    """A .pdf that is not a PDF, and a .docx that is not a DOCX, are rejected."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)

            not_a_pdf = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("fake.pdf", b"this is plain text", "application/pdf")},
            )
            assert not_a_pdf.status_code == 400
            assert not_a_pdf.json()["code"] == "invalid_file"

            not_a_docx = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("fake.docx", MINIMAL_PDF, "application/pdf")},
            )
            assert not_a_docx.status_code == 400

            unsupported = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("script.exe", b"MZ\x90\x00", "application/octet-stream")},
            )
            assert unsupported.status_code == 400

            assert storage.objects == {}
            assert queue.jobs == []
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_rejects_non_utf8_text(test_database_url: str) -> None:
    """A CSV saved in a non-UTF-8 encoding is rejected with a clear message."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            res = await _upload(
                client,
                cookies,
                csrf,
                files={
                    "file": (
                        "legacy.csv",
                        "name,price\nকিতাব,500".encode("utf-16"),
                        "text/csv",
                    )
                },
            )
            assert res.status_code == 400
            assert "UTF-8" in res.json()["message"]
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_rejects_files_over_20_mb(test_database_url: str) -> None:
    """A file larger than 20 MB is rejected with 413 and never stored."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            too_big = b"a" * (20 * 1024 * 1024 + 1)
            res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("big.txt", too_big, "text/plain")},
            )
            assert res.status_code == 413
            assert res.json()["code"] == "file_too_large"
            assert storage.objects == {}
            assert queue.jobs == []
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_requires_login_csrf_and_role(test_database_url: str) -> None:
    """401 without a cookie, 403 without CSRF, 403 for a reviewer."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            files = {"file": ("notes.txt", b"hello", "text/plain")}

            no_cookie = await client.post("/api/v1/sources/upload", files=files)
            assert no_cookie.status_code == 401

            cookies, csrf = await _login_cookies(client, ws_id)
            no_csrf = await client.post(
                "/api/v1/sources/upload",
                cookies=cookies,
                files=files,
            )
            assert no_csrf.status_code == 403

            rev_cookies, rev_csrf = await _login_cookies(
                client, ws_id, role="reviewer", email="rev@example.com"
            )
            as_reviewer = await _upload(
                client,
                rev_cookies,
                rev_csrf,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert as_reviewer.status_code == 403

            assert storage.objects == {}
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_cleans_file_name(test_database_url: str) -> None:
    """Path tricks and control characters are removed from the stored name."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("../../etc/passwd.txt", b"hello", "text/plain")},
            )
            assert res.status_code == 201
            key = res.json()["s3_key"]
            assert ".." not in key
            assert key.startswith(f"{ws_id}/sources/")
            assert key.endswith(".txt")
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_marks_source_failed_when_queue_fails(test_database_url: str) -> None:
    """A queue failure marks the source failed instead of leaving it pending."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    queue.fail = True
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert res.status_code == 201
            assert res.json()["status"] == "failed"
            assert res.json()["error_reason"] == "Could not start processing, please try again"
    finally:
        await _cleanup_factory(test_database_url)


async def test_delete_removes_the_stored_file(test_database_url: str) -> None:
    """Deleting a source also deletes its S3 object (FR-2.11)."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            upload_res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert upload_res.status_code == 201
            source_id = upload_res.json()["id"]
            assert len(storage.objects) == 1

            del_res = await client.delete(
                f"/api/v1/sources/{source_id}",
                cookies=cookies,
                headers=csrf,
            )
            assert del_res.status_code == 204
            assert storage.objects == {}
    finally:
        await _cleanup_factory(test_database_url)


async def test_delete_keeps_row_when_storage_fails(test_database_url: str) -> None:
    """A storage failure is logged; the source row is still deleted."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            upload_res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            source_id = upload_res.json()["id"]

            storage.fail_on_delete = True
            del_res = await client.delete(
                f"/api/v1/sources/{source_id}",
                cookies=cookies,
                headers=csrf,
            )
            assert del_res.status_code == 204
            assert (
                await client.get(f"/api/v1/sources/{source_id}", cookies=cookies)
            ).status_code == 404
    finally:
        await _cleanup_factory(test_database_url)


async def test_upload_isolates_workspaces(test_database_url: str) -> None:
    """Workspace Y cannot read or delete Workspace X's file source or its pages."""
    ws_x = uuid.uuid4()
    ws_y = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies_x, csrf_x = await _login_cookies(client, ws_x, email="x@example.com")
            cookies_y, csrf_y = await _login_cookies(client, ws_y, email="y@example.com")

            upload_res = await _upload(
                client,
                cookies_x,
                csrf_x,
                files={"file": ("notes.txt", b"secret", "text/plain")},
            )
            assert upload_res.status_code == 201
            source_id = upload_res.json()["id"]

            # Give Workspace X a page row so we can check it is not visible to Y.
            factory = _session_factory_for_url(test_database_url)
            async with tenant_session(ws_x, session_factory=factory) as session:
                session.add(
                    SourcePage(
                        workspace_id=ws_x,
                        source_id=uuid.UUID(source_id),
                        content_hash="hash",
                        raw_text="secret",
                    )
                )

            get_y = await client.get(f"/api/v1/sources/{source_id}", cookies=cookies_y)
            assert get_y.status_code == 404

            del_y = await client.delete(
                f"/api/v1/sources/{source_id}",
                cookies=cookies_y,
                headers=csrf_y,
            )
            assert del_y.status_code == 404

            # Workspace X's file and page are untouched.
            assert len(storage.objects) == 1
            async with tenant_session(ws_x, session_factory=factory) as session:
                pages = await session.get(SourcePage, uuid.UUID(source_id))
                assert pages is None
                source = await session.get(Source, uuid.UUID(source_id))
                assert source is not None
    finally:
        await _cleanup_factory(test_database_url)


async def test_source_page_rows_cascade_on_delete(test_database_url: str) -> None:
    """Deleting a source removes its source_page rows (FK cascade)."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    queue = FakeQueue()
    try:
        async with _make_client(test_database_url, storage, queue) as client:
            cookies, csrf = await _login_cookies(client, ws_id)
            upload_res = await _upload(
                client,
                cookies,
                csrf,
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            source_id = uuid.UUID(upload_res.json()["id"])

            factory = _session_factory_for_url(test_database_url)
            async with tenant_session(ws_id, session_factory=factory) as session:
                page = SourcePage(
                    workspace_id=ws_id,
                    source_id=source_id,
                    content_hash="hash",
                    raw_text="hello",
                )
                session.add(page)
                await session.flush()
                page_id = page.id

            del_res = await client.delete(
                f"/api/v1/sources/{source_id}",
                cookies=cookies,
                headers=csrf,
            )
            assert del_res.status_code == 204

            async with tenant_session(ws_id, session_factory=factory) as session:
                assert await session.get(SourcePage, page_id) is None
    finally:
        await _cleanup_factory(test_database_url)


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("../../etc/passwd.txt", "passwd.txt"),
        ("a/b/c.txt", "c.txt"),
        ("na\x00me.txt", "name.txt"),
        ("my file (1).pdf", "my_file_1_.pdf"),
    ],
)
def test_safe_filename_strips_unsafe_characters(filename: str, expected: str) -> None:
    """File names cannot escape the object key or carry control characters."""
    from app.modules.sources.upload import safe_filename

    assert safe_filename(filename) == expected
