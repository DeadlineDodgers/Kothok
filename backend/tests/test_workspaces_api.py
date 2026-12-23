"""API and RLS isolation tests for F1-3 workspaces, roles, invites, and switching."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.db import create_engine, get_engine, get_session_factory, tenant_session, uuid7
from app.core.errors import ConflictError
from app.main import create_app
from app.modules.auth.oauth import GoogleUserInfo
from app.modules.auth.service import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    upsert_app_user_and_create_session,
)
from app.modules.workspaces.models import Invite, Membership, Workspace


def _configure_db(test_database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


async def test_workspace_crud_invites_roles_and_isolation(
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_db(test_database_url, monkeypatch)
    app = create_app(
        Settings(
            app_env="ci",
            session_secret="test-secret",
            database_url=test_database_url,
        )
    )

    owner_sub = f"sub-owner-{uuid7()}"
    owner_email = f"owner-{uuid7()}@shop.bd"
    staff_sub = f"sub-staff-{uuid7()}"
    staff_email = f"staff-{uuid7()}@shop.bd"
    outsider_sub = f"sub-out-{uuid7()}"
    outsider_email = f"outsider-{uuid7()}@other.bd"

    try:
        owner_tok = await upsert_app_user_and_create_session(
            GoogleUserInfo(sub=owner_sub, email=owner_email, name="Owner")
        )
        outsider_tok = await upsert_app_user_and_create_session(
            GoogleUserInfo(sub=outsider_sub, email=outsider_email, name="Outsider")
        )

        # Conflict check: different google_sub with same email raises 409 ConflictError
        with pytest.raises(ConflictError, match="already linked"):
            await upsert_app_user_and_create_session(
                GoogleUserInfo(sub=f"evil-{uuid7()}", email=owner_email, name="Evil")
            )

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies={SESSION_COOKIE_NAME: owner_tok, CSRF_COOKIE_NAME: "csrf-1"},
            headers={"X-CSRF-Token": "csrf-1"},
        ) as owner_client:
            # 1. Owner creates a workspace
            create_res = await owner_client.post(
                "/api/v1/workspaces",
                json={
                    "name": "Dhaka Books",
                    "website_url": "https://dhakabooks.example",
                    "vertical": "ecommerce",
                },
            )
            assert create_res.status_code == 201
            ws_id = create_res.json()["id"]

            # 2. Owner lists workspaces (via app.user_id RLS) and switches into it
            ws_list = await owner_client.get("/api/v1/workspaces")
            assert ws_list.status_code == 200
            assert [w["id"] for w in ws_list.json()] == [ws_id]

            sw = await owner_client.post(
                "/api/v1/auth/switch-workspace",
                json={"workspace_id": ws_id},
            )
            assert sw.status_code == 200
            assert sw.json()["workspace_id"] == ws_id
            assert sw.json()["role"] == "owner"

            # 3. Last-owner guard: sole owner cannot demote themselves
            me = (await owner_client.get("/api/v1/auth/me")).json()
            demote = await owner_client.patch(
                f"/api/v1/workspaces/{ws_id}/members/{me['user_id']}",
                json={"role": "staff"},
            )
            assert demote.status_code == 400
            assert demote.json()["code"] == "last_owner"

            # 4. Owner invites staff teammate
            inv = await owner_client.post(
                f"/api/v1/workspaces/{ws_id}/invites",
                json={"email": staff_email, "role": "staff"},
            )
            assert inv.status_code == 201
            assert inv.json()["email"] == staff_email

        # 5. Invited staff signs in -> pending invite auto-accepted -> can switch workspace
        staff_tok = await upsert_app_user_and_create_session(
            GoogleUserInfo(sub=staff_sub, email=staff_email, name="Staff")
        )
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies={SESSION_COOKIE_NAME: staff_tok, CSRF_COOKIE_NAME: "csrf-2"},
            headers={"X-CSRF-Token": "csrf-2"},
        ) as staff_client:
            sw_staff = await staff_client.post(
                "/api/v1/auth/switch-workspace",
                json={"workspace_id": ws_id},
            )
            assert sw_staff.status_code == 200
            assert sw_staff.json()["role"] == "staff"

            # Staff can read members, but cannot invite (403)
            members = await staff_client.get(f"/api/v1/workspaces/{ws_id}/members")
            assert members.status_code == 200
            assert len(members.json()) == 2

            forbidden_inv = await staff_client.post(
                f"/api/v1/workspaces/{ws_id}/invites",
                json={"email": "another@shop.bd", "role": "reviewer"},
            )
            assert forbidden_inv.status_code == 403

        # 6. Isolation: outsider cannot see Dhaka Books or switch to it
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies={SESSION_COOKIE_NAME: outsider_tok, CSRF_COOKIE_NAME: "csrf-3"},
            headers={"X-CSRF-Token": "csrf-3"},
        ) as outsider_client:
            out_list = await outsider_client.get("/api/v1/workspaces")
            assert out_list.status_code == 200
            assert ws_id not in [w["id"] for w in out_list.json()]

            out_sw = await outsider_client.post(
                "/api/v1/auth/switch-workspace",
                json={"workspace_id": ws_id},
            )
            assert out_sw.status_code == 403

        # 7. DB-level RLS isolation check: another workspace sees 0 rows
        other_ws_id = uuid7()
        engine = create_engine(test_database_url)
        factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            engine, expire_on_commit=False
        )
        try:
            async with tenant_session(other_ws_id, session_factory=factory) as db_sess:
                assert (await db_sess.execute(select(Workspace))).scalars().all() == []
                assert (await db_sess.execute(select(Membership))).scalars().all() == []
                assert (await db_sess.execute(select(Invite))).scalars().all() == []

            # Unset session also sees 0 rows
            async with factory() as db_sess, db_sess.begin():
                await db_sess.execute(text("SELECT 1"))
                assert (await db_sess.execute(select(Workspace))).scalars().all() == []
                assert (await db_sess.execute(select(Membership))).scalars().all() == []
                assert (await db_sess.execute(select(Invite))).scalars().all() == []
        finally:
            await engine.dispose()
    finally:
        await get_engine().dispose()
        get_settings.cache_clear()
        get_engine.cache_clear()
        get_session_factory.cache_clear()
        _ = uuid


async def test_dev_login_non_seeded_email_can_create_workspace(database_url: str) -> None:
    """Dev Login with a non-seeded email creates app_user on workspace creation (#100)."""
    app = create_app(
        Settings(
            app_env="local",
            dev_login_enabled=True,
            session_secret="test-secret",
            database_url=database_url,
        )
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        login = await client.post(
            "/api/v1/auth/dev-login",
            json={"email": f"me-{uuid7()}@example.com"},
        )
        assert login.status_code == 200
        csrf = login.cookies[CSRF_COOKIE_NAME]
        created = await client.post(
            "/api/v1/workspaces",
            headers={"X-CSRF-Token": csrf},
            json={
                "name": "Me Shop",
                "website_url": "https://me.example",
                "vertical": "ecommerce",
                "languages": ["bn", "en"],
            },
        )
        assert created.status_code == 201
        assert created.json()["name"] == "Me Shop"


async def test_dev_login_with_a_google_account_email_gets_409(database_url: str) -> None:
    """Dev Login must not take over an email that a Google account already uses (#100)."""
    email = f"google-{uuid7()}@example.com"
    await upsert_app_user_and_create_session(
        GoogleUserInfo(sub=f"sub-{uuid7()}", email=email, name="Google User")
    )
    app = create_app(
        Settings(
            app_env="local",
            dev_login_enabled=True,
            session_secret="test-secret",
            database_url=database_url,
        )
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        login = await client.post("/api/v1/auth/dev-login", json={"email": email})
        assert login.status_code == 200
        res = await client.post(
            "/api/v1/workspaces",
            headers={"X-CSRF-Token": login.cookies[CSRF_COOKIE_NAME]},
            json={
                "name": "Me Shop",
                "website_url": "https://me.example",
                "vertical": "ecommerce",
                "languages": ["bn", "en"],
            },
        )
    assert res.status_code == 409
    assert res.json()["code"] == "account_conflict"
