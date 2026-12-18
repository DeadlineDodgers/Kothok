"""Tests for F4-1 arq worker and seed chunk embedding job."""

import uuid

from app.modules.answer_engine.jobs import DEFAULT_SEED_CHUNKS, embed_chunks_job
from app.providers.fakes import FakeEmbedder
from app.worker import WorkerSettings

_WORKSPACE_ID = uuid.UUID("0193a000-0000-7000-8000-000000000001")


async def test_embed_chunks_job_embeds_seed_chunks_and_is_idempotent() -> None:
    chunks = [dict(c) for c in DEFAULT_SEED_CHUNKS]
    ctx = {"embedder": FakeEmbedder()}

    first = await embed_chunks_job(ctx, _WORKSPACE_ID, chunks)
    assert first == {"embedded": 2, "skipped": 0}
    assert all(isinstance(c["embedding"], list) and len(c["embedding"]) > 0 for c in chunks)

    # Second run without force skips already-embedded chunks
    second = await embed_chunks_job(ctx, _WORKSPACE_ID, chunks)
    assert second == {"embedded": 0, "skipped": 2}

    # With force=True, all chunks are re-embedded
    forced = await embed_chunks_job(ctx, _WORKSPACE_ID, chunks, force=True)
    assert forced == {"embedded": 2, "skipped": 0}


def test_worker_settings_registers_embed_job() -> None:
    assert embed_chunks_job in WorkerSettings.functions
