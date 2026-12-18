"""Integration tests for ingest_file_job (F2-3 Slice B)."""

from __future__ import annotations

import uuid

import pytest
from arq import Retry
from sqlalchemy import delete, select

from app.core.db import tenant_session
from app.core.storage import FakeStorage, StorageError
from app.modules.sources.jobs import MAX_INGEST_TRIES, UNEXPECTED_FAILURE_REASON, ingest_file_job
from app.modules.sources.models import Source, SourcePage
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
    factory = _session_factory_for_url(database_url)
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


async def test_ingest_file_job_success_and_idempotent_retry(test_database_url: str) -> None:
    """ingest_file_job parses Bangla text, sets done + page_count, and is idempotent."""
    ws_id = uuid.uuid4()
    storage = FakeStorage()
    src_id, s3_key = await _create_file_source(test_database_url, ws_id, filename="faq.txt")
    await storage.put(s3_key, "আমাদের পণ্য ১০০% আসল।\nডেলিভারি ২৪ ঘণ্টায়।".encode())

    try:
        await ingest_file_job(
            {"job_try": 1},
            ws_id,
            src_id,
            storage=storage,
            database_url=test_database_url,
        )
        # Re-run (simulating a retry) and verify pages are not duplicated
        await ingest_file_job(
            {"job_try": 2},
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
            assert src.status == "done"
            assert src.page_count == 1
            assert src.error_reason is None
            assert len(pages) == 1
            assert "১০০% আসল" in pages[0].raw_text
            assert pages[0].is_legacy_bangla is False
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
        factory = _session_factory_for_url(test_database_url)
        async with tenant_session(ws_id, session_factory=factory) as session:
            src = (await session.execute(select(Source).where(Source.id == src_id))).scalar_one()
            assert src.status == "failed"
            assert src.error_reason == UNEXPECTED_FAILURE_REASON
    finally:
        await _cleanup_source(test_database_url, ws_id, src_id)
