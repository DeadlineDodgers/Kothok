"""Shared test fixtures."""

import os
from collections.abc import AsyncIterator

import pytest

from app.core.config import get_settings
from app.core.db import get_engine, get_session_factory


@pytest.fixture
def test_database_url() -> str:
    """Live Postgres URL (app role). Skips on a laptop without it; fails in CI."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    if os.environ.get("CI"):
        pytest.fail("TEST_DATABASE_URL must be set in CI so isolation tests run")
    pytest.skip("TEST_DATABASE_URL not set; skipping live PostgreSQL test")


@pytest.fixture
async def database_url(
    test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[str]:
    monkeypatch.setenv("DATABASE_URL", test_database_url)
    caches = (get_settings, get_engine, get_session_factory)
    for cache in caches:
        cache.cache_clear()
    yield test_database_url
    await get_engine().dispose()
    for cache in caches:
        cache.cache_clear()
