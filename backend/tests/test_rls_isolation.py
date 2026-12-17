"""PostgreSQL RLS isolation tests (NFR-S-01, ADR-0007)."""

import os
from typing import Any, cast

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import RlsProbe, create_engine, tenant_session, uuid7


def _get_test_db_url() -> str | None:
    return os.environ.get("TEST_DATABASE_URL")


async def test_rls_isolates_workspaces_and_fails_closed() -> None:
    db_url = _get_test_db_url()
    if not db_url:
        pytest.skip("TEST_DATABASE_URL not set; skipping live PostgreSQL RLS isolation test")

    engine = create_engine(db_url)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)

    ws_a = uuid7()
    ws_b = uuid7()
    probe_a_id = uuid7()

    try:
        # 1. Workspace A inserts a row and can read it back
        async with tenant_session(ws_a, session_factory=factory) as session:
            session.add(RlsProbe(id=probe_a_id, workspace_id=ws_a, label="secret-a"))

        async with tenant_session(ws_a, session_factory=factory) as session:
            rows = (await session.execute(select(RlsProbe))).scalars().all()
            assert [r.id for r in rows] == [probe_a_id]

        # 2. Workspace B cannot read or delete Workspace A's row
        async with tenant_session(ws_b, session_factory=factory) as session:
            rows_b = (await session.execute(select(RlsProbe))).scalars().all()
            assert rows_b == []
            del_res = cast(
                CursorResult[Any],
                await session.execute(delete(RlsProbe).where(RlsProbe.id == probe_a_id)),
            )
            assert del_res.rowcount == 0

        # 3. Session without app.workspace_id set returns 0 rows (fail-closed)
        async with factory() as session, session.begin():
            unset_rows = (await session.execute(select(RlsProbe))).scalars().all()
            assert unset_rows == []
            val: str | None = (
                await session.execute(text("SELECT current_setting('app.workspace_id', true)"))
            ).scalar_one()
            assert val in (None, "")

        # 4. Cleanup as Workspace A
        async with tenant_session(ws_a, session_factory=factory) as session:
            await session.execute(delete(RlsProbe).where(RlsProbe.id == probe_a_id))
    finally:
        await engine.dispose()
