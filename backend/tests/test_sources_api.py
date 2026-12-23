"""API and PostgreSQL RLS isolation tests for F2-2 URL sources."""

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from workspace_helpers import ensure_workspace

from app.core.config import Settings
from app.core.db import create_engine, tenant_session
from app.main import create_app
from app.modules.sources.models import Source, VocabularyTerm
from app.modules.sources.service import _session_factory_for_url


def _make_async_client(test_database_url: str) -> AsyncClient:
    app = create_app(
        Settings(
            app_env="local",
            database_url=test_database_url,
            dev_login_enabled=True,
            session_secret="test-secret",
        )
    )
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _login_cookies(
    client: AsyncClient,
    workspace_id: uuid.UUID,
    *,
    role: str = "owner",
    email: str = "owner@example.com",
) -> tuple[dict[str, str], dict[str, str]]:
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


async def test_sources_crud_and_validation(test_database_url: str) -> None:
    """Create, list, get, delete URL sources; verify 403 (role & CSRF), 404, 422, updated_at."""
    ws_id = uuid.uuid4()
    try:
        await ensure_workspace(_session_factory_for_url(test_database_url), ws_id)
        async with _make_async_client(test_database_url) as client:
            owner_cookies, owner_csrf = await _login_cookies(client, ws_id, role="owner")
            rev_cookies, rev_csrf = await _login_cookies(
                client, ws_id, role="reviewer", email="rev@example.com"
            )

            # 403: POST with session cookie but missing X-CSRF-Token header
            no_csrf = await client.post(
                "/api/v1/sources/url",
                json={"url": "https://shop.example.com/faq"},
                cookies=owner_cookies,
            )
            assert no_csrf.status_code == 403

            # Happy path: create URL source
            create_res = await client.post(
                "/api/v1/sources/url",
                json={"url": "https://shop.example.com/faq", "title": "Shop FAQ"},
                cookies=owner_cookies,
                headers=owner_csrf,
            )
            assert create_res.status_code == 201
            created = create_res.json()
            src_id = created["id"]
            assert created["workspace_id"] == str(ws_id)
            assert created["kind"] == "url"
            assert created["status"] == "pending"
            assert created["page_count"] == 0

            # List & get
            list_res = await client.get("/api/v1/sources", cookies=owner_cookies)
            assert list_res.status_code == 200
            assert [item["id"] for item in list_res.json()["items"]] == [src_id]

            get_res = await client.get(f"/api/v1/sources/{src_id}", cookies=owner_cookies)
            assert get_res.status_code == 200
            assert get_res.json()["title"] == "Shop FAQ"

            # 422: bad scheme, > 2000 char URL, or forbidden fields
            bad_scheme = await client.post(
                "/api/v1/sources/url",
                json={"url": "ftp://example.com/file"},
                cookies=owner_cookies,
                headers=owner_csrf,
            )
            assert bad_scheme.status_code == 422

            long_url = "https://example.com/" + ("a" * 2000)
            too_long = await client.post(
                "/api/v1/sources/url",
                json={"url": long_url},
                cookies=owner_cookies,
                headers=owner_csrf,
            )
            assert too_long.status_code == 422

            extra_field = await client.post(
                "/api/v1/sources/url",
                json={"url": "https://example.com/", "status": "done"},
                cookies=owner_cookies,
                headers=owner_csrf,
            )
            assert extra_field.status_code == 422

            # 403: reviewer cannot create or delete
            rev_create = await client.post(
                "/api/v1/sources/url",
                json={"url": "https://example.com/"},
                cookies=rev_cookies,
                headers=rev_csrf,
            )
            assert rev_create.status_code == 403

            rev_delete = await client.delete(
                f"/api/v1/sources/{src_id}",
                cookies=rev_cookies,
                headers=rev_csrf,
            )
            assert rev_delete.status_code == 403

            # 404: unknown ID
            missing_res = await client.get(
                f"/api/v1/sources/{uuid.uuid4()}",
                cookies=owner_cookies,
            )
            assert missing_res.status_code == 404

            # updated_at advances on DB update and deleting a processing source works
            factory = _session_factory_for_url(test_database_url)
            async with tenant_session(ws_id, session_factory=factory) as session:
                await session.execute(
                    update(Source).where(Source.id == uuid.UUID(src_id)).values(status="processing")
                )
            proc_res = await client.get(f"/api/v1/sources/{src_id}", cookies=owner_cookies)
            assert proc_res.status_code == 200
            assert proc_res.json()["status"] == "processing"
            assert proc_res.json()["updated_at"] >= created["updated_at"]

            del_res = await client.delete(
                f"/api/v1/sources/{src_id}",
                cookies=owner_cookies,
                headers=owner_csrf,
            )
            assert del_res.status_code == 204
            assert (
                await client.get(f"/api/v1/sources/{src_id}", cookies=owner_cookies)
            ).status_code == 404
    finally:
        await _cleanup_factory(test_database_url)


async def test_sources_api_isolates_workspaces(test_database_url: str) -> None:
    """Workspace Y cannot list, get, or delete Workspace X's source via the API."""
    ws_x = uuid.uuid4()
    ws_y = uuid.uuid4()
    try:
        await ensure_workspace(_session_factory_for_url(test_database_url), ws_x)
        await ensure_workspace(_session_factory_for_url(test_database_url), ws_y)
        async with _make_async_client(test_database_url) as client:
            cookies_x, csrf_x = await _login_cookies(client, ws_x, email="x@example.com")
            cookies_y, csrf_y = await _login_cookies(client, ws_y, email="y@example.com")

            create_res = await client.post(
                "/api/v1/sources/url",
                json={"url": "https://tenant-x.example.com/"},
                cookies=cookies_x,
                headers=csrf_x,
            )
            assert create_res.status_code == 201
            src_x_id = create_res.json()["id"]

            # Workspace Y cannot list, get, or delete Workspace X's source
            list_y = await client.get("/api/v1/sources", cookies=cookies_y)
            assert list_y.status_code == 200
            assert list_y.json()["items"] == []

            get_y = await client.get(f"/api/v1/sources/{src_x_id}", cookies=cookies_y)
            assert get_y.status_code == 404

            del_y = await client.delete(
                f"/api/v1/sources/{src_x_id}",
                cookies=cookies_y,
                headers=csrf_y,
            )
            assert del_y.status_code == 404

            # Cleanup as Workspace X
            del_x = await client.delete(
                f"/api/v1/sources/{src_x_id}",
                cookies=cookies_x,
                headers=csrf_x,
            )
            assert del_x.status_code == 204
    finally:
        await _cleanup_factory(test_database_url)


async def test_source_and_vocabulary_fk_reject_missing_workspace(test_database_url: str) -> None:
    """source.workspace_id and vocabulary_term.workspace_id enforce FK to workspace (#54)."""
    missing_ws = uuid.uuid4()
    factory = _session_factory_for_url(test_database_url)
    try:
        with pytest.raises(IntegrityError):
            async with tenant_session(missing_ws, session_factory=factory) as session:
                session.add(
                    Source(
                        id=uuid.uuid4(),
                        workspace_id=missing_ws,
                        kind="url",
                        title="Orphan",
                        url="https://orphan.example",
                        status="pending",
                    )
                )

        with pytest.raises(IntegrityError):
            async with tenant_session(missing_ws, session_factory=factory) as session:
                session.add(
                    VocabularyTerm(
                        id=uuid.uuid4(),
                        workspace_id=missing_ws,
                        term="orphan",
                        variants=["orphan"],
                    )
                )
    finally:
        await _cleanup_factory(test_database_url)


async def test_deleting_workspace_cascades_to_sources_and_vocabulary(
    test_database_url: str,
) -> None:
    """Deleting a workspace cascades to its source and vocabulary_term rows (#54)."""
    admin_url = os.environ.get("DATABASE_ADMIN_URL")
    if not admin_url:
        pytest.skip("DATABASE_ADMIN_URL not set; skipping cascade delete test")

    ws_id = uuid.uuid4()
    factory = _session_factory_for_url(test_database_url)
    admin_engine = create_engine(admin_url)
    try:
        await ensure_workspace(factory, ws_id)
        async with tenant_session(ws_id, session_factory=factory) as session:
            session.add(
                Source(
                    id=uuid.uuid4(),
                    workspace_id=ws_id,
                    kind="url",
                    title="Cascade Test",
                    url="https://cascade.example",
                    status="pending",
                )
            )
            session.add(
                VocabularyTerm(
                    id=uuid.uuid4(),
                    workspace_id=ws_id,
                    term="cascade-term",
                    variants=["cascade"],
                )
            )

        async with admin_engine.begin() as conn:
            await conn.execute(text("DELETE FROM workspace WHERE id = :wid"), {"wid": ws_id})
            src_count = await conn.scalar(
                text("SELECT count(*) FROM source WHERE workspace_id = :wid"), {"wid": ws_id}
            )
            vocab_count = await conn.scalar(
                text("SELECT count(*) FROM vocabulary_term WHERE workspace_id = :wid"),
                {"wid": ws_id},
            )
        assert src_count == 0
        assert vocab_count == 0
    finally:
        await admin_engine.dispose()
        await _cleanup_factory(test_database_url)
