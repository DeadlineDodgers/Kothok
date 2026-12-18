"""Shared test fixtures."""

import os

import pytest


@pytest.fixture
def test_database_url() -> str:
    """Live Postgres URL (app role). Skips on a laptop without it; fails in CI."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        return url
    if os.environ.get("CI"):
        pytest.fail("TEST_DATABASE_URL must be set in CI so isolation tests run")
    pytest.skip("TEST_DATABASE_URL not set; skipping live PostgreSQL test")
