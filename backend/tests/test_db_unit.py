"""Unit tests for UUIDv7, RLS SQL helpers, and tenant_session."""

import uuid
from typing import Any

from app.core.db import tenant_session, uuid7
from app.core.rls import disable_rls_sql, enable_rls_sql


def test_uuid7_is_version_7_and_unique() -> None:
    first = uuid7()
    second = uuid7()
    assert first.version == 7
    assert second.version == 7
    assert first != second


def test_rls_sql_helpers_include_force_and_workspace_setting() -> None:
    up = enable_rls_sql("items")
    assert up[0] == "ALTER TABLE items ENABLE ROW LEVEL SECURITY"
    assert up[1] == "ALTER TABLE items FORCE ROW LEVEL SECURITY"
    assert "current_setting('app.workspace_id', true)" in up[2]
    assert "WITH CHECK" in up[2]

    down = disable_rls_sql("items")
    assert down[0] == "DROP POLICY IF EXISTS items_workspace_isolation ON items"
    assert down[1] == "ALTER TABLE items NO FORCE ROW LEVEL SECURITY"
    assert down[2] == "ALTER TABLE items DISABLE ROW LEVEL SECURITY"


async def test_tenant_session_sets_local_workspace_id() -> None:
    executed: list[tuple[str, dict[str, Any]]] = []

    class _FakeBegin:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *_args: object) -> None:
            return None

    class _FakeSession:
        def begin(self) -> _FakeBegin:
            return _FakeBegin()

        async def execute(self, stmt: Any, params: dict[str, Any]) -> None:
            executed.append((str(stmt), params))

    class _FakeFactory:
        def __call__(self) -> "_FakeFactory":
            return self

        async def __aenter__(self) -> _FakeSession:
            return _FakeSession()

        async def __aexit__(self, *_args: object) -> None:
            return None

    wid = uuid.UUID("01933b4a-0000-7000-8000-000000000001")
    async with tenant_session(wid, session_factory=_FakeFactory()) as session:  # type: ignore[arg-type]
        assert session is not None

    assert len(executed) == 1
    sql_text, params = executed[0]
    assert "set_config('app.workspace_id'" in sql_text
    assert params == {"wid": str(wid)}
