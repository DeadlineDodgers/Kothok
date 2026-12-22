"""Conditional reranker with clear-winner skip and timeout fallback (F4-6, FR-4.05, ADR-0012)."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.logging import get_logger
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers.base import ProviderError, ProviderTimeoutError, Reranker

_logger = get_logger(__name__)

DEFAULT_RERANK_TOP_N = 10
"""Maximum number of top RRF chunks sent to the reranker (ADR-0012)."""

DEFAULT_CLEAR_WINNER_RATIO = 1.5
"""Skip reranking when top RRF score beats #2 by at least this ratio."""

RerankStatus = Literal[
    "reranked",
    "skipped_single",
    "skipped_clear_winner",
    "timeout_fallback",
    "error_fallback",
]


@dataclass(frozen=True, slots=True)
class RerankResult:
    """Outcome of conditional reranking."""

    chunks: list[RetrievedChunk]
    status: RerankStatus


def is_clear_winner(
    chunks: Sequence[RetrievedChunk],
    *,
    ratio: float = DEFAULT_CLEAR_WINNER_RATIO,
) -> bool:
    """Return True when <= 1 chunk exists or the #1 RRF score clearly leads #2."""
    if len(chunks) <= 1:
        return True
    first = chunks[0].rrf_score
    second = chunks[1].rrf_score
    if second <= 0.0:
        return first > 0.0
    return first >= second * ratio


def _format_rerank_doc(chunk: RetrievedChunk) -> str:
    """Include heading_path with content so short chunks keep section context."""
    heading = chunk.heading_path.strip() if chunk.heading_path else ""
    if heading:
        return f"{heading}\n{chunk.content}"
    return chunk.content


async def rerank_chunks(
    reranker: Reranker,
    query: str,
    chunks: Sequence[RetrievedChunk],
    *,
    timeout_ms: int = 120,
    top_n: int = DEFAULT_RERANK_TOP_N,
    clear_winner_ratio: float = DEFAULT_CLEAR_WINNER_RATIO,
) -> RerankResult:
    """Rerank top chunks within timeout_ms, falling back to RRF order on skip or timeout."""
    if len(chunks) <= 1:
        return RerankResult(chunks=list(chunks), status="skipped_single")
    if is_clear_winner(chunks, ratio=clear_winner_ratio):
        return RerankResult(chunks=list(chunks), status="skipped_clear_winner")
    if timeout_ms <= 0:
        return RerankResult(chunks=list(chunks), status="timeout_fallback")

    candidates = list(chunks[:top_n])
    rest = list(chunks[top_n:])
    timeout_sec = timeout_ms / 1000.0
    docs = [_format_rerank_doc(c) for c in candidates]

    try:
        scores = await asyncio.wait_for(
            reranker.rerank(query, docs, timeout=timeout_sec),
            timeout=timeout_sec,
        )
    except (TimeoutError, ProviderTimeoutError):
        _logger.warning(
            "rerank_timeout_fallback",
            timeout_ms=timeout_ms,
            candidates=len(candidates),
        )
        return RerankResult(chunks=list(chunks), status="timeout_fallback")
    except ProviderError as exc:
        _logger.warning("rerank_error_fallback", provider=exc.provider, error=str(exc))
        return RerankResult(chunks=list(chunks), status="error_fallback")
    except Exception as exc:
        _logger.warning(
            "rerank_unexpected_error_fallback",
            error_type=type(exc).__name__,
            error=str(exc),
        )
        return RerankResult(chunks=list(chunks), status="error_fallback")

    if len(scores) != len(candidates):
        _logger.warning(
            "rerank_score_count_mismatch",
            expected=len(candidates),
            got=len(scores),
        )
        return RerankResult(chunks=list(chunks), status="error_fallback")

    reordered = [
        chunk
        for _score, chunk in sorted(
            zip(scores, candidates, strict=True),
            key=lambda item: (item[0], item[1].rrf_score),
            reverse=True,
        )
    ]
    return RerankResult(chunks=[*reordered, *rest], status="reranked")
