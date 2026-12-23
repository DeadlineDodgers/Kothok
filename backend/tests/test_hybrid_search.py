"""Unit, PostgreSQL RRF, EXPLAIN ANALYZE, and RLS tests for hybrid search (F4-2)."""

import os
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import create_engine, tenant_session, uuid7
from app.core.rls import enable_rls_sql
from app.modules.answer_engine.retrieval import (
    explain_hybrid_search,
    format_vector_literal,
    hybrid_search,
)
from app.providers.fakes import FakeEmbedder

# TODO(#28): switch to F2-5's migrated knowledge_chunk table once it lands.
_CREATE_KNOWLEDGE_CHUNK_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_chunk (
    id uuid PRIMARY KEY,
    workspace_id uuid NOT NULL,
    source_id uuid NOT NULL,
    source_page_id uuid NULL,
    content text NOT NULL,
    heading_path text NULL,
    review_status text NOT NULL DEFAULT 'pending',
    release_from integer NULL,
    release_to integer NULL,
    embedding vector(8) NULL
);
"""

_CREATE_TRGM_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS ix_knowledge_chunk_content_trgm
ON knowledge_chunk USING gin (content gin_trgm_ops);
"""


def test_format_vector_literal_and_validation() -> None:
    assert format_vector_literal([0.5, 1.0]) == "[0.50000000,1.00000000]"
    with pytest.raises(ValueError, match="empty"):
        format_vector_literal([])


async def test_hybrid_search_validation_rejects_bad_limits(test_database_url: str) -> None:
    engine = create_engine(test_database_url)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with tenant_session(uuid7(), session_factory=factory) as session:
            with pytest.raises(ValueError, match=">= 1"):
                await hybrid_search(
                    session,
                    workspace_id=uuid7(),
                    query_text="delivery",
                    query_embedding=[0.1] * 8,
                    release_version=1,
                    top_k=0,
                )
            with pytest.raises(ValueError, match="release_version"):
                await hybrid_search(
                    session,
                    workspace_id=uuid7(),
                    query_text="delivery",
                    query_embedding=[0.1] * 8,
                    release_version=0,
                )
    finally:
        await engine.dispose()


async def test_hybrid_search_rrf_release_filter_rls_and_explain(
    test_database_url: str,
) -> None:
    engine = create_engine(test_database_url)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(engine, expire_on_commit=False)
    embedder = FakeEmbedder(dimensions=8)

    ws_a = uuid7()
    ws_b = uuid7()
    source_a = uuid7()
    source_b = uuid7()

    chunk_both_id = uuid7()
    chunk_vec_only_id = uuid7()
    chunk_trgm_only_id = uuid7()
    chunk_pending_id = uuid7()
    chunk_future_release_id = uuid7()
    chunk_expired_release_id = uuid7()
    chunk_unreleased_id = uuid7()
    chunk_ws_b_id = uuid7()

    query_text = "ঢাকা ডেলিভারি চার্জ"
    [query_vec] = await embedder.embed([query_text])
    # Slightly shifted vector for a vector-only match without Bangla trigram overlap
    near_vec = [round(v + 0.01, 6) for v in query_vec]
    far_vec = [0.99 if i % 2 == 0 else -0.99 for i in range(8)]

    admin_url = os.environ.get("DATABASE_ADMIN_URL")
    if not admin_url:
        pytest.skip("DATABASE_ADMIN_URL not set; skipping temporary knowledge_chunk setup")
    admin_engine = create_engine(admin_url)

    created_table = False
    try:
        async with admin_engine.begin() as conn:
            exists = bool(
                (
                    await conn.execute(
                        text("SELECT to_regclass('public.knowledge_chunk') IS NOT NULL")
                    )
                ).scalar_one()
            )
            if not exists:
                created_table = True
                await conn.execute(text(_CREATE_KNOWLEDGE_CHUNK_SQL))
                await conn.execute(text(_CREATE_TRGM_INDEX_SQL))
                await conn.execute(
                    text("GRANT SELECT, INSERT, UPDATE, DELETE ON knowledge_chunk TO app")
                )
                for stmt in enable_rls_sql("knowledge_chunk"):
                    await conn.execute(text(stmt))

        rows = [
            (
                chunk_both_id,
                ws_a,
                source_a,
                "ঢাকা ডেলিভারি চার্জ ৬০ টাকা এবং ২৪-৪৮ ঘণ্টা লাগে।",
                "Delivery > Dhaka",
                "approved",
                1,
                None,
                format_vector_literal(query_vec),
            ),
            (
                chunk_vec_only_id,
                ws_a,
                source_a,
                "Standard shipping inside capital city takes two business days.",
                "Delivery > Capital",
                "approved",
                1,
                None,
                format_vector_literal(near_vec),
            ),
            (
                chunk_trgm_only_id,
                ws_a,
                source_a,
                "ঢাকার বাইরে ডেলিভারি চার্জ ১২০ টাকা।",
                "Delivery > Outside",
                "approved",
                1,
                None,
                format_vector_literal(far_vec),
            ),
            (
                chunk_pending_id,
                ws_a,
                source_a,
                "ঢাকা ডেলিভারি চার্জ বিনামূল্যে (unapproved draft).",
                "Draft",
                "pending",
                1,
                None,
                format_vector_literal(query_vec),
            ),
            (
                chunk_future_release_id,
                ws_a,
                source_a,
                "ঢাকা ডেলিভারি চার্জ ৮০ টাকা (release 2).",
                "Future",
                "approved",
                2,
                None,
                format_vector_literal(query_vec),
            ),
            (
                chunk_expired_release_id,
                ws_a,
                source_a,
                "ঢাকা ডেলিভারি চার্জ ৫০ টাকা (expired).",
                "Expired",
                "approved",
                1,
                1,
                format_vector_literal(query_vec),
            ),
            (
                chunk_unreleased_id,
                ws_a,
                source_a,
                "ঢাকা ডেলিভারি চার্জ ৯০ টাকা (not in any release).",
                "Unreleased",
                "approved",
                None,
                None,
                format_vector_literal(query_vec),
            ),
            (
                chunk_ws_b_id,
                ws_b,
                source_b,
                "ঢাকা ডেলিভারি চার্জ Workspace B secret.",
                "Secret",
                "approved",
                1,
                None,
                format_vector_literal(query_vec),
            ),
        ]

        insert_sql = text(
            """
            INSERT INTO knowledge_chunk (
                id, workspace_id, source_id, source_page_id, content,
                heading_path, review_status, release_from, release_to, embedding
            ) VALUES (
                :id, :workspace_id, :source_id, NULL, :content,
                :heading_path, :review_status, :release_from, :release_to,
                CAST(:embedding AS vector)
            )
            """
        )

        # Ensure parent workspace and source rows exist when running against F2-5/F2+#54
        for ws_id, src_id in ((ws_a, source_a), (ws_b, source_b)):
            uid = uuid.uuid4()
            async with factory() as ws_session, ws_session.begin():
                await ws_session.execute(
                    text("SELECT upsert_app_user(:uid, :sub, :email, :name)"),
                    {
                        "uid": uid,
                        "sub": f"test:{uid}",
                        "email": f"{uid}@test.local",
                        "name": "Test",
                    },
                )
                await ws_session.execute(
                    text(
                        "SELECT create_workspace_for_user("
                        ":wid, :mid, :uid, :name, :url, :vertical, :langs, :tz)"
                    ),
                    {
                        "wid": ws_id,
                        "mid": uuid.uuid4(),
                        "uid": uid,
                        "name": "Test Shop",
                        "url": "https://shop.example",
                        "vertical": "ecommerce",
                        "langs": ["bn", "en"],
                        "tz": "Asia/Dhaka",
                    },
                )
            async with tenant_session(ws_id, session_factory=factory) as session:
                await session.execute(
                    text(
                        "INSERT INTO source (id, workspace_id, kind, title, status) "
                        "VALUES (:id, :wid, 'url', 'Hybrid search test source', 'done') "
                        "ON CONFLICT (id) DO NOTHING"
                    ),
                    {"id": str(src_id), "wid": str(ws_id)},
                )

        for row in rows:
            target_ws: uuid.UUID = row[1]
            async with tenant_session(target_ws, session_factory=factory) as session:
                await session.execute(
                    insert_sql,
                    {
                        "id": str(row[0]),
                        "workspace_id": str(row[1]),
                        "source_id": str(row[2]),
                        "content": row[3],
                        "heading_path": row[4],
                        "review_status": row[5],
                        "release_from": row[6],
                        "release_to": row[7],
                        "embedding": row[8],
                    },
                )

        # 1. Workspace A retrieves only approved release-1 chunks, with dual-match ranked #1
        async with tenant_session(ws_a, session_factory=factory) as session:
            results = await hybrid_search(
                session,
                workspace_id=ws_a,
                query_text=query_text,
                query_embedding=query_vec,
                release_version=1,
                top_k=5,
            )
            result_ids = [r.id for r in results]
            assert result_ids[0] == chunk_both_id
            assert results[0].vec_rank is not None
            assert results[0].trgm_rank is not None
            assert chunk_vec_only_id in result_ids
            assert chunk_trgm_only_id in result_ids
            assert chunk_pending_id not in result_ids
            assert chunk_future_release_id not in result_ids
            assert chunk_expired_release_id not in result_ids
            assert chunk_unreleased_id not in result_ids
            assert chunk_ws_b_id not in result_ids

            # 2. RLS blocks cross-tenant read even if workspace_id param is spoofed to ws_b
            spoofed = await hybrid_search(
                session,
                workspace_id=ws_b,
                query_text=query_text,
                query_embedding=query_vec,
                release_version=1,
            )
            assert spoofed == []

            # 3. EXPLAIN ANALYZE runs in one query without materializing a shared CTE
            plan = await explain_hybrid_search(
                session,
                workspace_id=ws_a,
                query_text=query_text,
                query_embedding=query_vec,
                release_version=1,
            )
            plan_text = "\n".join(plan)
            assert "Execution Time:" in plan_text, plan_text
            assert "CTE Scan" not in plan_text, plan_text

        # 4. Unset session fails closed (0 rows)
        async with factory() as bare_session:
            bare_results = await hybrid_search(
                bare_session,
                workspace_id=ws_a,
                query_text=query_text,
                query_embedding=query_vec,
                release_version=1,
            )
            assert bare_results == []
    finally:
        for ws_id, src_id in ((ws_a, source_a), (ws_b, source_b)):
            async with tenant_session(ws_id, session_factory=factory) as session:
                await session.execute(
                    text("DELETE FROM source WHERE id = :id"),
                    {"id": str(src_id)},
                )
        if created_table:
            async with admin_engine.begin() as conn:
                await conn.execute(text("DROP TABLE IF EXISTS knowledge_chunk"))
        await admin_engine.dispose()
        await engine.dispose()
