"""Background worker job signatures on the `ingest` queue (F2-1)."""

import uuid
from typing import Any


async def ingest_file_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Download an uploaded file from S3, parse it, and trigger chunking."""
    # TODO(#26): implement S3 download, file parsing, and Bangla legacy-font check.
    _ = (ctx, workspace_id, source_id)


async def crawl_site_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Crawl a website with SSRF guard, page/depth limits, and browser fallback."""
    # TODO(#27): implement robots.txt, SSRF guard, httpx/trafilatura, and Playwright fallback.
    _ = (ctx, workspace_id, source_id)


async def chunk_source_job(
    ctx: dict[str, Any],
    workspace_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Split parsed source pages into structure-aware knowledge chunks."""
    # TODO(#28): implement structure-aware chunker writing pending knowledge_chunk rows.
    _ = (ctx, workspace_id, source_id)
