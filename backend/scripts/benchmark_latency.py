"""Measure the first Answer Engine latency baseline (F4-4, NFR-P-02, NFR-P-03)."""

from __future__ import annotations

import asyncio
import os
import statistics

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import create_engine, tenant_session, uuid7
from app.core.rls import enable_rls_sql
from app.core.tracing import InMemoryTraceSink
from app.modules.answer_engine.engine import GroundedAnswerEngine, PostgresRetriever
from app.modules.answer_engine.interface import AnswerRequest
from app.modules.answer_engine.retrieval import format_vector_literal
from app.providers.fakes import FakeEmbedder, FakeLLM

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


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, round((pct / 100.0) * (len(ordered) - 1))))
    return ordered[idx]


async def main() -> None:
    db_url = os.environ["DATABASE_URL"]
    admin_url = os.environ["DATABASE_ADMIN_URL"]
    admin_engine = create_engine(admin_url)
    app_engine = create_engine(db_url)
    factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        app_engine, expire_on_commit=False
    )
    embedder = FakeEmbedder(dimensions=8)
    ws_id = uuid7()
    src_id = uuid7()
    question = "ঢাকা ডেলিভারি চার্জ কত?"
    [vec] = await embedder.embed([question])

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
                await conn.execute(
                    text("GRANT SELECT, INSERT, UPDATE, DELETE ON knowledge_chunk TO app")
                )
                for stmt in enable_rls_sql("knowledge_chunk"):
                    await conn.execute(text(stmt))

        async with tenant_session(ws_id, session_factory=factory) as session:
            await session.execute(
                text(
                    """
                    INSERT INTO knowledge_chunk (
                        id, workspace_id, source_id, source_page_id, content,
                        heading_path, review_status, release_from, release_to, embedding
                    ) VALUES (
                        :id, :workspace_id, :source_id, NULL, :content,
                        'Delivery', 'approved', 1, NULL, CAST(:embedding AS vector)
                    )
                    """
                ),
                {
                    "id": str(uuid7()),
                    "workspace_id": str(ws_id),
                    "source_id": str(src_id),
                    "content": "ঢাকা ডেলিভারি চার্জ ৬০ টাকা।",
                    "embedding": format_vector_literal(vec),
                },
            )

        sink = InMemoryTraceSink()
        engine = GroundedAnswerEngine(
            embedder=embedder,
            llm=FakeLLM(response_text="ঢাকায় ডেলিভারি চার্জ ৬০ টাকা।"),
            retriever=PostgresRetriever(session_factory=factory),
            trace_sink=sink,
        )

        # Warm up connection pool once before measuring 25 turns.
        _ = [
            c
            async for c in engine.stream_answer(
                AnswerRequest(workspace_id=ws_id, question=question, release_version=1)
            )
        ]
        sink.traces.clear()

        for _ in range(25):
            _ = [
                c
                async for c in engine.stream_answer(
                    AnswerRequest(workspace_id=ws_id, question=question, release_version=1)
                )
            ]

        for metric_name, extractor in (
            ("embed_ms", lambda t: t.span_ms("embed") or 0.0),
            ("retrieve_ms", lambda t: t.span_ms("retrieve") or 0.0),
            ("llm_first_token_ms", lambda t: t.span_ms("llm_first_token") or 0.0),
            ("own_ms", lambda t: t.own_ms),
            ("total_ms", lambda t: t.total_ms),
        ):
            vals = [extractor(t) for t in sink.traces]
            p50 = statistics.median(vals)
            p95 = _percentile(vals, 95)
            print(f"{metric_name}: p50={p50:.2f} ms, p95={p95:.2f} ms (n={len(vals)})")
    finally:
        if created_table:
            async with admin_engine.begin() as conn:
                await conn.execute(text("DROP TABLE IF EXISTS knowledge_chunk"))
        await admin_engine.dispose()
        await app_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
