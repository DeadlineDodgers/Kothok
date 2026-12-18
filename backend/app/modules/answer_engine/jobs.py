"""Background arq jobs for the Answer Engine (F4-1, ADR-0014)."""

import uuid
from typing import Any

from app.core.logging import get_logger
from app.providers.base import Embedder
from app.providers.registry import get_providers

_logger = get_logger(__name__)

DEFAULT_SEED_CHUNKS: list[dict[str, Any]] = [
    {
        "id": "0193a000-0000-7000-8000-000000000101",
        "content": "Dhaka delivery takes 24-48 hours and costs 60 BDT.",
        "embedding": None,
    },
    {
        "id": "0193a000-0000-7000-8000-000000000102",
        "content": "ঢাকার বাইরে ডেলিভারি চার্জ ১২০ টাকা এবং ৩-৫ দিন সময় লাগে।",
        "embedding": None,
    },
]


async def embed_chunks_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID,
    chunks: list[dict[str, Any]] | None = None,
    *,
    force: bool = False,
) -> dict[str, int]:
    """Embed seed or workspace chunks in batch using the configured Embedder."""
    embedder: Embedder = ctx.get("embedder") or get_providers().embedder
    target_chunks = chunks if chunks is not None else [dict(c) for c in DEFAULT_SEED_CHUNKS]

    to_embed = [c for c in target_chunks if force or c.get("embedding") is None]
    skipped = len(target_chunks) - len(to_embed)

    if to_embed:
        vectors = await embedder.embed([str(c["content"]) for c in to_embed])
        for chunk, vec in zip(to_embed, vectors, strict=True):
            chunk["embedding"] = vec
        # TODO(#37): Persist knowledge_chunk embeddings inside tenant_session(workspace_id).

    _logger.info(
        "embed_chunks_job_finished",
        workspace_id=str(workspace_id),
        embedded=len(to_embed),
        skipped=skipped,
    )
    return {"embedded": len(to_embed), "skipped": skipped}
