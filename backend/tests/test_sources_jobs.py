"""Integration tests for ingest_file_job, chunk_source_job, and knowledge_chunk RLS."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from arq import Retry
from sqlalchemy import delete, select, text
from sqlalchemy.exc import OperationalError

from app.core.db import tenant_session
from app.core.storage import FakeStorage, StorageError
from app.modules.sources import jobs as jobs_module
from app.modules.sources.chunker import ChunkDraft
from app.modules.sources.jobs import (
    MAX_INGEST_TRIES,
    UNEXPECTED_FAILURE_REASON,
    chunk_source_job,
    ingest_file_job,
)
from app.modules.sources.models import KnowledgeChunk, Source, SourcePage
from app.modules.sources.service import _session_factory_for_url
from app.modules.sources.upload import build_object_key
from app.worker import IngestWorkerSettings, WorkerSettings


class _FailingStorage(FakeStorage):
    async def get(self, key: str) -> bytes:
        raise StorageError(f"Simulated S3 outage for {key}")


class _BuggyStorage(FakeStorage):
    async def get(self, key: str) -> bytes:
        raise RuntimeError(f"Simulated unexpected bug for {key}")


async def _create_file_source(
    database_url: str,
    workspace_id: uuid.UUID,
    *,
    filename: str,
) -> tuple[uuid.UUID, str]:
    from sqlalchemy import select, text

    from app.modules.workspaces.models import Workspace

    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        if await session.scalar(select(Workspace).where(Workspace.id == workspace_id)) is None:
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
                        "wid": workspace_id,
                        "mid": uuid.uuid4(),
                        "uid": uid,
                        "name": "Test Shop",
                        "url": "https://shop.example",
                        "vertical": "ecommerce",
                        "langs": ["bn", "en"],
                        "tz": "Asia/Dhaka",
                    },
                )
    source_id = uuid.uuid4()
    s3_key = build_object_key(workspace_id, source_id, filename)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        session.add(
            Source(
                id=source_id,
                workspace_id=workspace_id,
                kind="file",
                title=filename,
                s3_key=s3_key,
                status="pending",
            )
        )
    return source_id, s3_key


async def _cleanup_source(database_url: str, workspace_id: uuid.UUID, source_id: uuid.UUID) -> None:
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        await session.execute(delete(Source).where(Source.id == source_id))
    await factory.kw["bind"].dispose()
    _session_factory_for_url.cache_clear()


def test_worker_settings_separate_queues() -> None:
    """IngestWorkerSettings uses the ingest queue without changing WorkerSettings."""
    assert not hasattr(WorkerSettings, "queue_name")
    assert IngestWorkerSettings.queue_name == "ingest"
    assert IngestWorkerSettings.max_tries == 3
    assert ingest_file_job in IngestWorkerSettings.functions
    assert chunk_source_job in IngestWorkerSettings.functions


async def test_ingest_and_chunk_job_idempotency(test_database_url: str) -> None:
    """ingest_file_job saves pages + pending chunks; re-running chunk_source_job is idempotent."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="faq.md")
    await storage.put(
        s3_key,
        "# Shipping\nআমাদের পণ্য ১০০% আসল।\nডেলিভারি ২৪ ঘণ্টায়।".encode(),
    )

    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        # Re-run both ingest_file_job and chunk_source_job to verify idempotency
        await ingest_file_job(
            {"job_try": 2},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        await chunk_source_job(
            {"job_try": 1},
            ws_id,
            src_id,
            database_url=test_database_url,
        )

        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            pages = (
                (await session.execute(select(SourcePage).where(SourcePage.source_id == src_id)))
                .scalars()
                .all()
            )
            chunks = (
                (
                    await session.execute(
                        select(KnowledgeChunk).where(KnowledgeChunk.source_id == src_id)
                    )
                )
                .scalars()
                .all()
            )
            assert src.status == "done"
            assert src.page_count == 1
            assert len(pages) == 1
            assert len(chunks) == 1
            assert chunks[0].heading_path == "Shipping"
            assert chunks[0].review_status == "pending"
            assert chunks[0].source_page_id == pages[0].id
            assert "১০০% আসল" in chunks[0].content
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_knowledge_chunk_rls_isolation(test_database_url: str) -> None:
    """Workspace Y and unset sessions cannot read or delete Workspace X's knowledge_chunk rows."""
    ws_x = uuid.uuid4()
    ws_y = uuid.uuid4()
    storage = FakeStorage()
    src_x, s3_key = await _create_file_source(test_database_url, ws_x, filename="x.txt")
    await storage.put(s3_key, b"Secret workspace X product guide.")

    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_x,
            src_x,
            storage=storage,
            database_url=test_database_url,
        )
        factory = _session_factory_for_url(test_database_url)

        async with tenant_session(ws_y, session_factory=factory) as session:
            y_chunks = (await session.execute(select(KnowledgeChunk))).scalars().all()
            assert y_chunks == []

        async with factory() as session, session.begin():
            unset_chunks = (await session.execute(select(KnowledgeChunk))).scalars().all()
            assert unset_chunks == []
            val: str | None = (
                await session.execute(text("SELECT current_setting('app.workspace_id', true)"))
            ).scalar_one()
            assert val in (None, "")
    finally:
        await _cleanup_source(test_database_url, ws_x, src_x)


async def test_ingest_file_job_chunk_cap_exceeded_fails(
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exceeding MAX_CHUNKS_PER_SOURCE marks the source failed with a plain reason."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="huge.txt")
    await storage.put(s3_key, b"Line one.\nLine two.\nLine three.")
    monkeypatch.setattr("app.modules.sources.jobs.MAX_CHUNKS_PER_SOURCE", 1)
    monkeypatch.setattr(
        "app.modules.sources.jobs.chunk_text",
        lambda _raw, **_kw: [
            ChunkDraft(content="a", heading_path=None),
            ChunkDraft(content="b", heading_path=None),
        ],
    )

    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            assert src.status == "failed"
            assert src.error_reason == "Source exceeds 20,000 chunk limit"
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_ingest_file_job_rolls_back_pages_when_chunk_insert_fails(
    test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If chunk insertion fails, pages and source status are rolled back together."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="rollback.txt")
    await storage.put(s3_key, b"Some valid text to parse and chunk.")

    async def _fail_persist(*_args: Any, **_kwargs: Any) -> None:
        raise OperationalError("INSERT", {}, Exception("simulated DB failure"))

    monkeypatch.setattr("app.modules.sources.jobs._persist_pages_and_chunks", _fail_persist)

    try:
        await ingest_file_job(
            {"job_try": MAX_INGEST_TRIES},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            pages = (
                (await session.execute(select(SourcePage).where(SourcePage.source_id == src_id)))
                .scalars()
                .all()
            )
            chunks = (
                (
                    await session.execute(
                        select(KnowledgeChunk).where(KnowledgeChunk.source_id == src_id)
                    )
                )
                .scalars()
                .all()
            )
            assert src.status == "failed"
            assert pages == []
            assert chunks == []
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_ingest_file_job_permanent_error_fails_immediately(test_database_url: str) -> None:
    """Permanent errors (e.g. empty/scanned file) mark failed right away without Retry."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="empty.txt")
    await storage.put(s3_key, b"   \n  ")

    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            assert src.status == "failed"
            assert src.error_reason == "No text found. Is this a scanned PDF?"
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_ingest_file_job_temporary_error_retries_then_fails(test_database_url: str) -> None:
    """Temporary StorageError raises Retry on tries 1..2 and sets failed on try 3."""
    ws_id = uuid.uuid4()
    failing_storage = _FailingStorage()
    src_id, _ = await _create_file_source(test_database_url, ws_id, filename="doc.txt")

    try:
        with pytest.raises(Retry):
            await ingest_file_job(
                {"job_try": 1},
                ws_id,
                src_id,
                storage=failing_storage,
                database_url=test_database_url,
            )

        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            assert src.status == "processing"

        await ingest_file_job(
            {"job_try": MAX_INGEST_TRIES},
            ws_id,
            src_id,
            storage=failing_storage,
            database_url=test_database_url,
        )
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            assert src.status == "failed"
            assert src.error_reason == "Could not download file from storage"
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_ingest_file_job_deleted_source_stops_quietly(test_database_url: str) -> None:
    """If the source was deleted before or during the job, the job exits quietly."""
    ws_id = uuid.uuid4()
    missing_src_id = uuid.uuid4()
    storage = FakeStorage()
    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_id,
            missing_src_id,
            storage=storage,
            database_url=test_database_url,
        )
    finally:
        factory = _session_factory_for_url(test_database_url)
        await factory.kw["bind"].dispose()
        _session_factory_for_url.cache_clear()


async def _source_status(
    database_url: str, workspace_id: uuid.UUID, source_id: uuid.UUID
) -> tuple[str, str | None]:
    factory = _session_factory_for_url(database_url)
    async with tenant_session(workspace_id, session_factory=factory) as session:
        src = (await session.execute(select(Source).where(Source.id == source_id))).scalar_one()
        return src.status, src.error_reason


async def test_ingest_file_job_unexpected_error_never_stays_processing(
    test_database_url: str,
) -> None:
    """An unplanned error is retried by arq, and the last try marks the source failed."""
    ws_id = uuid.uuid4()
    buggy_storage = _BuggyStorage()
    src_id, _ = await _create_file_source(test_database_url, ws_id, filename="doc.txt")

    try:
        with pytest.raises(RuntimeError):
            await ingest_file_job(
                {"job_try": 1},
                ws_id,
                src_id,
                storage=buggy_storage,
                database_url=test_database_url,
            )

        await ingest_file_job(
            {"job_try": MAX_INGEST_TRIES},
            ws_id,
            src_id,
            storage=buggy_storage,
            database_url=test_database_url,
        )
        assert await _source_status(test_database_url, ws_id, src_id) == (
            "failed",
            UNEXPECTED_FAILURE_REASON,
        )
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_chunk_source_job_unexpected_error_never_stays_processing(
    test_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """chunk_source_job has the same last-try guard as ingest_file_job."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="faq.txt")
    await storage.put(s3_key, b"Delivery is free in Dhaka for orders over 1000 taka.")

    def _broken_chunker(*_args: Any, **_kwargs: Any) -> list[ChunkDraft]:
        raise RuntimeError("Simulated chunker bug")

    try:
        await ingest_file_job(
            {"job_try": 1}, ws_id, src_id, storage=storage, database_url=test_database_url
        )
        monkeypatch.setattr(jobs_module, "chunk_text", _broken_chunker)
        with pytest.raises(RuntimeError):
            await chunk_source_job({"job_try": 1}, ws_id, src_id, database_url=test_database_url)
        await chunk_source_job(
            {"job_try": MAX_INGEST_TRIES}, ws_id, src_id, database_url=test_database_url
        )
        assert await _source_status(test_database_url, ws_id, src_id) == (
            "failed",
            UNEXPECTED_FAILURE_REASON,
        )
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)


async def test_rechunk_and_reingest_keep_reviewed_chunks(test_database_url: str) -> None:
    """Approved chunks may belong to a knowledge release (ADR-0026), so they are never deleted."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="faq.txt")
    await storage.put(s3_key, b"Delivery is free in Dhaka for orders over 1000 taka.")
    factory = _session_factory_for_url(test_database_url)

    try:
        await ingest_file_job(
            {"job_try": 1}, ws_id, src_id, storage=storage, database_url=test_database_url
        )
        async with tenant_session(ws_id, session_factory=factory) as session:
            chunk = (
                await session.execute(
                    select(KnowledgeChunk).where(KnowledgeChunk.source_id == src_id)
                )
            ).scalar_one()
            chunk.review_status = "approved"
            approved_id = chunk.id

        await chunk_source_job({"job_try": 1}, ws_id, src_id, database_url=test_database_url)
        await ingest_file_job(
            {"job_try": 1}, ws_id, src_id, storage=storage, database_url=test_database_url
        )

        async with tenant_session(ws_id, session_factory=factory) as session:
            rows = (
                (
                    await session.execute(
                        select(KnowledgeChunk).where(KnowledgeChunk.source_id == src_id)
                    )
                )
                .scalars()
                .all()
            )
            by_status = sorted((r.review_status, r.id == approved_id) for r in rows)
            assert by_status == [("approved", True), ("pending", False)]
        assert (await _source_status(test_database_url, ws_id, src_id))[0] == "done"
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)
