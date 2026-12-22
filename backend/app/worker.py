"""arq worker entrypoint (ADR-0014, architecture.md §6.1)."""

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.modules.answer_engine.jobs import embed_chunks_job
from app.modules.sources.jobs import chunk_source_job, ingest_file_job

# TODO(#37): Run WorkerSettings in docker-compose.yml too, once F4-2 persists embeddings.


class WorkerSettings:
    """arq worker configuration for batch jobs."""

    functions = [embed_chunks_job]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)


class IngestWorkerSettings:
    """arq worker configuration for the `ingest` queue (ADR-0014)."""

    functions = [ingest_file_job, chunk_source_job]
    queue_name = "ingest"
    max_tries = 3
    # The Compose health check reads this signal, so it must be fresh.
    health_check_interval = 30
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
