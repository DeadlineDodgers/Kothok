"""Tests for Google OAuth (ADR-0018), CSRF protection (NFR-S-05), and DB sessions."""

import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import create_engine, uuid7
from app.core.errors import UnauthorizedError
from app.main import create_app
from app.modules.auth.models import AppUser, Session
from app.modules.auth.oauth import GoogleUserInfo, get_google_oauth
from app.modules.auth.schemas import AuthUserResponse
from app.modules.auth.service import (
    CSRF_COOKIE_NAME,
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    hash_token,
    sign_session,
    upsert_app_user_and_create_session,
)


class _FakeGoogleOAuth:
    def __init__(self, *, email_verified: bool = True) -> None:
        self._email_verified = email_verified

    def build_authorize_url(self, redirect_uri: str, state: str) -> str:
        return f"https://accounts.google.com/o/oauth2/v2/auth?state={state}&redirect_uri={redirect_uri}"

    async def exchange_code(self, code: str, redirect_uri: str) -> GoogleUserInfo:
        _ = (code, redirect_uri)
        if not self._email_verified:
            raise UnauthorizedError("Google email is not verified")
        return GoogleUserInfo(
            sub="google-sub-123",
            email="owner@shop.bd",
            name="Shop Owner",
            email_verified=True,
        )


async def test_google_login_and_callback_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app(
        Settings(
            app_env="ci",
            session_secret="test-secret",
            google_client_id="cid",
            google_client_secret="csec",
            frontend_url="http://localhost:3000",
        )
    )
    app.dependency_overrides[get_google_oauth] = lambda: _FakeGoogleOAuth()

    async def _fake_upsert(_user_info: GoogleUserInfo) -> str:
        return "opaque-session-token-123"

    monkeypatch.setattr(
        "app.modules.auth.router.upsert_app_user_and_create_session",
        _fake_upsert,
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", follow_redirects=False
    ) as client:
        login_resp = await client.get("/api/v1/auth/google/login")
        assert login_resp.status_code == 302
        assert OAUTH_STATE_COOKIE_NAME in login_resp.cookies
        location = login_resp.headers["location"]
        assert location.startswith("https://accounts.google.com/")
        state = parse_qs(urlparse(location).query)["state"][0]

        # Mismatched state is rejected
        bad_cb = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "abc", "state": "wrong-state"},
        )
        assert bad_cb.status_code == 400
        assert bad_cb.json()["code"] == "invalid_oauth_state"

        # Valid state creates session + CSRF cookies and redirects to dashboard
        ok_cb = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "abc", "state": state},
        )
        assert ok_cb.status_code == 302
        assert ok_cb.headers["location"] == "http://localhost:3000/dashboard"
        assert ok_cb.cookies[SESSION_COOKIE_NAME] == "opaque-session-token-123"
        assert CSRF_COOKIE_NAME in ok_cb.cookies


async def test_unverified_google_email_rejected() -> None:
    app = create_app(
        Settings(
            app_env="ci",
            session_secret="test-secret",
            google_client_id="cid",
            google_client_secret="csec",
        )
    )
    app.dependency_overrides[get_google_oauth] = lambda: _FakeGoogleOAuth(email_verified=False)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test", follow_redirects=False
    ) as client:
        login_resp = await client.get("/api/v1/auth/google/login")
        state = parse_qs(urlparse(login_resp.headers["location"]).query)["state"][0]
        resp = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "abc", "state": state},
        )
        assert resp.status_code == 401

    with pytest.raises(UnauthorizedError, match="not verified"):
        await upsert_app_user_and_create_session(
            GoogleUserInfo(sub="s1", email="x@y.com", name="X", email_verified=False)
        )


async def test_dev_hmac_cookie_rejected_in_production() -> None:
    secret = "prod-strong-secret-value"
    app = create_app(Settings(app_env="production", session_secret=secret))
    dev_user = AuthUserResponse(
        user_id=uuid7(),
        email="owner@demo.local",
        workspace_id=uuid7(),
        role="owner",
    )
    token = sign_session(dev_user, secret)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE_NAME: token},
    ) as client:
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401


async def test_fresh_google_user_without_workspace_blocked_from_workspace_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))
    fresh_user = AuthUserResponse(
        user_id=uuid7(),
        email="fresh@shop.bd",
        workspace_id=None,
        role=None,
    )

    async def _fake_resolve(_raw: str) -> AuthUserResponse:
        return fresh_user

    monkeypatch.setattr("app.modules.auth.service._resolve_db_session", _fake_resolve)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        cookies={SESSION_COOKIE_NAME: "opaque-token-no-dot"},
    ) as client:
        me = await client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["workspace_id"] is None
        assert me.json()["role"] is None

        ws = await client.get(f"/api/v1/workspaces/{uuid7()}")
        assert ws.status_code == 403

        srcs = await client.get("/api/v1/sources")
        assert srcs.status_code == 403


async def test_csrf_blocks_missing_or_mismatched_token_on_logout_and_post() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret", dev_login_enabled=True))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post("/api/v1/auth/dev-login", json={})

        missing_ws = await client.post(
            "/api/v1/workspaces",
            json={
                "name": "Shop",
                "website_url": "https://shop.bd",
                "vertical": "ecommerce",
            },
        )
        assert missing_ws.status_code == 403

        missing = await client.post("/api/v1/auth/logout")
        assert missing.status_code == 403
        assert missing.json()["code"] == "forbidden"

        wrong = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "wrong"})
        assert wrong.status_code == 403

        ok = await client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": client.cookies[CSRF_COOKIE_NAME]},
        )
        assert ok.status_code == 204


async def test_db_session_functions_and_app_user_rls(test_database_url: str) -> None:
    engine = create_engine(test_database_url)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)
    raw_token = f"test-token-{uuid7()}"
    digest = hash_token(raw_token)
    sub_alice = f"sub-alice-{uuid7()}"
    sub_bob = f"sub-bob-{uuid7()}"
    alice_email = f"alice-{uuid7()}@example.com"
    bob_email = f"bob-{uuid7()}@example.com"

    try:
        async with factory() as session, session.begin():
            uid1: uuid.UUID = (
                await session.execute(
                    text("SELECT upsert_app_user(:id, :sub, :email, :name)"),
                    {"id": uuid7(), "sub": sub_alice, "email": alice_email, "name": "Alice"},
                )
            ).scalar_one()
            uid2: uuid.UUID = (
                await session.execute(
                    text("SELECT upsert_app_user(:id, :sub, :email, :name)"),
                    {"id": uuid7(), "sub": sub_bob, "email": bob_email, "name": "Bob"},
                )
            ).scalar_one()
            await session.execute(
                text(
                    "SELECT create_user_session(:id, :uid, :thash, now() + interval '1 day', NULL)"
                ),
                {"id": uuid7(), "uid": uid1, "thash": digest},
            )

        # Different google_sub cannot take over Alice's email
        with pytest.raises(IntegrityError):
            async with factory() as session, session.begin():
                await session.execute(
                    text("SELECT upsert_app_user(:id, :sub, :email, :name)"),
                    {
                        "id": uuid7(),
                        "sub": f"attacker-{uuid7()}",
                        "email": alice_email,
                        "name": "Attacker",
                    },
                )

        # resolve_session returns Alice's session with workspace_id=None (no demo fallback)
        async with factory() as session, session.begin():
            resolved = (
                await session.execute(
                    text("SELECT user_id, workspace_id, email FROM resolve_session(:thash)"),
                    {"thash": digest},
                )
            ).first()
            assert resolved is not None
            assert str(resolved.user_id) == str(uid1)
            assert resolved.workspace_id is None
            assert resolved.email == alice_email

        # RLS on app_user & session: Bob (app.user_id = uid2) cannot see Alice's rows
        async with factory() as session, session.begin():
            await session.execute(
                text("SELECT set_config('app.user_id', :uid, true)"),
                {"uid": str(uid2)},
            )
            users = (await session.execute(select(AppUser))).scalars().all()
            assert [str(u.id) for u in users] == [str(uid2)]
            sessions = (await session.execute(select(Session))).scalars().all()
            assert sessions == []

        # revoke_user_session invalidates the token
        async with factory() as session, session.begin():
            await session.execute(
                text("SELECT revoke_user_session(:thash)"),
                {"thash": digest},
            )
            after = (
                await session.execute(
                    text("SELECT user_id FROM resolve_session(:thash)"),
                    {"thash": digest},
                )
            ).first()
            assert after is None
    finally:
        await engine.dispose()
