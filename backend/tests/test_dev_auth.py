"""Tests for dev-only login stub and signed session cookies (FR-1.08)."""

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app
from app.modules.auth.service import SESSION_COOKIE_NAME


async def test_dev_login_sets_cookie_and_me_returns_user() -> None:
    app = create_app(Settings(app_env="local", session_secret="dev-secret", dev_login_enabled=True))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        login_resp = await client.post(
            "/api/v1/auth/dev-login",
            json={"email": "owner@shop.bd", "role": "owner"},
        )
        assert login_resp.status_code == 200
        data = login_resp.json()
        assert data["email"] == "owner@shop.bd"
        assert data["role"] == "owner"
        assert SESSION_COOKIE_NAME in login_resp.cookies

        me_resp = await client.get("/api/v1/auth/me")
        assert me_resp.status_code == 200
        assert me_resp.json() == data


async def test_dev_login_disabled_in_production_even_if_flag_true() -> None:
    app = create_app(
        Settings(
            app_env="production",
            session_secret="prod-strong-secret-value",
            dev_login_enabled=True,
        )
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/v1/auth/dev-login", json={})

    assert resp.status_code == 404
    assert resp.json()["code"] == "not_found"


async def test_dev_login_forbidden_when_flag_false() -> None:
    app = create_app(
        Settings(app_env="local", session_secret="dev-secret", dev_login_enabled=False)
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/v1/auth/dev-login", json={})

    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden"


async def test_me_rejects_missing_or_tampered_cookie() -> None:
    app = create_app(Settings(app_env="local", session_secret="dev-secret", dev_login_enabled=True))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        missing = await client.get("/api/v1/auth/me")
        assert missing.status_code == 401

        tampered = await client.get(
            "/api/v1/auth/me",
            cookies={SESSION_COOKIE_NAME: "eyJlbWFpbCI6ImFkbWluIn0=.badsignature"},
        )
        assert tampered.status_code == 401
