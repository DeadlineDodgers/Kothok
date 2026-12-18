"""arq worker entrypoint (ADR-0014, architecture.md §6.1)."""

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.modules.answer_engine.jobs import embed_chunks_job

# TODO(#37): Add worker service to docker-compose.yml once F4-2 persists embeddings.


class WorkerSettings:
    """arq worker configuration for batch jobs."""

    functions = [embed_chunks_job]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
