"""Single-query hybrid search over approved workspace chunks (F4-2, ADR-0010)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_RETRIEVAL_SQL = Path(__file__).with_name("retrieval.sql").read_text(encoding="utf-8").strip()


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A knowledge chunk scored by hybrid vector + trigram RRF."""

    id: uuid.UUID
    source_id: uuid.UUID
    source_page_id: uuid.UUID | None
    content: str
    heading_path: str | None
    vec_rank: int | None
    trgm_rank: int | None
    rrf_score: float


def format_vector_literal(embedding: Sequence[float]) -> str:
    """Format a float sequence as a pgvector literal string."""
    if not embedding:
        raise ValueError("query_embedding must not be empty")
    return "[" + ",".join(f"{float(v):.8f}" for v in embedding) + "]"


def _build_params(
    *,
    workspace_id: uuid.UUID,
    query_text: str,
    query_embedding: Sequence[float],
    release_version: int,
    top_k: int,
    candidate_limit: int,
    rrf_k: int,
) -> dict[str, object]:
    if release_version < 1:
        raise ValueError("release_version must be >= 1")
    if top_k < 1 or candidate_limit < 1 or rrf_k < 1:
        raise ValueError("top_k, candidate_limit, and rrf_k must be >= 1")
    return {
        "workspace_id": str(workspace_id),
        "query_text": query_text,
        "query_embedding": format_vector_literal(query_embedding),
        "release_version": release_version,
        "candidate_limit": candidate_limit,
        "rrf_k": rrf_k,
        "top_k": top_k,
    }


async def hybrid_search(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    query_text: str,
    query_embedding: Sequence[float],
    release_version: int,
    top_k: int = 8,
    candidate_limit: int = 30,
    rrf_k: int = 60,
) -> list[RetrievedChunk]:
    """Run single-query pgvector + pg_trgm RRF retrieval inside a tenant session."""
    params = _build_params(
        workspace_id=workspace_id,
        query_text=query_text,
        query_embedding=query_embedding,
        release_version=release_version,
        top_k=top_k,
        candidate_limit=candidate_limit,
        rrf_k=rrf_k,
    )
    await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    await session.execute(text("SET LOCAL pg_trgm.word_similarity_threshold = 0.2"))
    result = await session.execute(text(_RETRIEVAL_SQL), params)
    rows = result.mappings().all()
    return [
        RetrievedChunk(
            id=uuid.UUID(str(row["id"])),
            source_id=uuid.UUID(str(row["source_id"])),
            source_page_id=(
                uuid.UUID(str(row["source_page_id"])) if row["source_page_id"] is not None else None
            ),
            content=str(row["content"]),
            heading_path=str(row["heading_path"]) if row["heading_path"] is not None else None,
            vec_rank=int(row["vec_rank"]) if row["vec_rank"] is not None else None,
            trgm_rank=int(row["trgm_rank"]) if row["trgm_rank"] is not None else None,
            rrf_score=float(row["rrf_score"]),
        )
        for row in rows
    ]


async def explain_hybrid_search(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    query_text: str,
    query_embedding: Sequence[float],
    release_version: int,
    top_k: int = 8,
    candidate_limit: int = 30,
    rrf_k: int = 60,
) -> list[str]:
    """Return PostgreSQL EXPLAIN ANALYZE plan lines for the hybrid search query."""
    params = _build_params(
        workspace_id=workspace_id,
        query_text=query_text,
        query_embedding=query_embedding,
        release_version=release_version,
        top_k=top_k,
        candidate_limit=candidate_limit,
        rrf_k=rrf_k,
    )
    await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    await session.execute(text("SET LOCAL pg_trgm.word_similarity_threshold = 0.2"))
    result = await session.execute(text(f"EXPLAIN ANALYZE {_RETRIEVAL_SQL}"), params)
    rows: Sequence[object] = result.scalars().all()
    return [str(line) for line in rows]
