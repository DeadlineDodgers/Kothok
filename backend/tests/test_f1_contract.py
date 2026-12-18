"""Contract tests for F1-1/F1-3 auth and workspace endpoints."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, get_settings
from app.core.db import get_engine, get_session_factory
from app.main import create_app


async def test_f1_auth_and_workspace_contract_stubs(
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    app = create_app(
        Settings(
            app_env="ci",
            session_secret="test-secret",
            dev_login_enabled=True,
            database_url=test_database_url,
        )
    )
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            unauth = await client.get("/api/v1/workspaces")
            assert unauth.status_code == 401

            g_login = await client.get("/api/v1/auth/google/login")
            assert g_login.status_code == 503

            login = await client.post("/api/v1/auth/dev-login", json={})
            assert login.status_code == 200
            csrf_headers = {"X-CSRF-Token": client.cookies["kothok_csrf"]}

            ws_list = await client.get("/api/v1/workspaces")
            assert ws_list.status_code == 200

            logged_out = await client.post("/api/v1/auth/logout", headers=csrf_headers)
            assert logged_out.status_code == 204
    finally:
        await get_engine().dispose()
        get_settings.cache_clear()
        get_engine.cache_clear()
        get_session_factory.cache_clear()
        _ = uuid
