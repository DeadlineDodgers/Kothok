"""Tests for FastAPI skeleton: /health, config, error format, and request_id logging."""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.main import create_app


async def test_health_ok_and_sets_request_id() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "env": "ci"}
    assert "x-request-id" in resp.headers
    assert len(resp.headers["x-request-id"]) > 0


async def test_health_echoes_custom_request_id() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health", headers={"X-Request-ID": "req-123"})

    assert resp.status_code == 200
    assert resp.headers["x-request-id"] == "req-123"


async def test_app_error_returns_standard_format() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))

    @app.get("/boom-app")
    async def boom_app() -> None:
        raise NotFoundError("Item missing", details={"item_id": "abc"})

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/boom-app")

    assert resp.status_code == 404
    assert resp.json() == {
        "code": "not_found",
        "message": "Item missing",
        "details": {"item_id": "abc"},
    }


async def test_validation_error_returns_standard_format() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))

    @app.get("/items/{item_id}")
    async def get_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/items/not-an-int")

    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "validation_error"
    assert body["message"] == "Request validation failed"
    assert "errors" in body["details"]


async def test_unhandled_exception_returns_500_without_leaking_details() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("secret-db-password-leak")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/crash")

    assert resp.status_code == 500
    assert resp.json() == {
        "code": "internal_error",
        "message": "An unexpected error occurred",
        "details": {},
    }
    assert "secret-db-password-leak" not in resp.text


def test_settings_reads_env_and_rejects_default_secret_in_production(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "change-me")

    with pytest.raises(ValidationError, match="SESSION_SECRET"):
        Settings()

    monkeypatch.setenv("SESSION_SECRET", "super-strong-random-secret")
    cfg = Settings()
    assert cfg.app_env == "production"
    assert cfg.session_secret == "super-strong-random-secret"
