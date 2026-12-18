"""Background job queue interface and arq adapter (ADR-0014).

The interface keeps the request path independent of the queue backend: tests use
`FakeQueue`, the app uses `ArqQueue` (arq on Redis).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from arq.connections import RedisSettings

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

_logger = get_logger(__name__)

INGEST_QUEUE = "ingest"
"""Queue name for ingestion jobs (ADR-0014)."""


class QueueError(Exception):
    """Raised when a job cannot be pushed to the queue."""


@runtime_checkable
class JobQueue(Protocol):
    """Minimal queue operations the application needs."""

    async def enqueue(
        self,
        function: str,
        *args: object,
        job_id: str | None = None,
        queue_name: str = INGEST_QUEUE,
    ) -> None:
        """Push a job onto a queue."""
        ...


class ArqQueue:
    """Job queue backed by arq on Redis (ADR-0014)."""

    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or get_settings()
        self._redis_settings = RedisSettings.from_dsn(cfg.redis_url)

    async def enqueue(
        self,
        function: str,
        *args: object,
        job_id: str | None = None,
        queue_name: str = INGEST_QUEUE,
    ) -> None:
        """Push a job onto a queue, failing loudly when Redis is unreachable."""
        from arq import create_pool

        pool = await create_pool(self._redis_settings)
        try:
            await pool.enqueue_job(function, *args, _job_id=job_id, _queue_name=queue_name)
        except Exception as exc:  # noqa: BLE001 - re-raised as a domain error
            raise QueueError(f"Could not enqueue {function}: {exc}") from exc
        finally:
            await pool.aclose()


class FakeQueue:
    """In-memory queue used by tests (CI has no Redis)."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, tuple[object, ...], str | None, str]] = []
        self.fail = False

    async def enqueue(
        self,
        function: str,
        *args: object,
        job_id: str | None = None,
        queue_name: str = INGEST_QUEUE,
    ) -> None:
        """Record the job, or raise when the fake is set to fail."""
        if self.fail:
            raise QueueError("fake queue failure")
        self.jobs.append((function, args, job_id, queue_name))
