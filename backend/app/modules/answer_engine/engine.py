"""Grounded streaming Answer Engine (F4-3, FR-4.01, FR-4.06, FR-4.07, FR-4.13)."""

from __future__ import annotations

import asyncio
import contextlib
import re
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Literal, Protocol, runtime_checkable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.db import tenant_session
from app.core.logging import get_logger
from app.core.tracing import AnswerTrace, LangfuseSink, TraceSink
from app.modules.answer_engine.cache import AnswerCache, NoOpAnswerCache
from app.modules.answer_engine.facts_lookup import FactLookup, NoOpFactLookup
from app.modules.answer_engine.interface import (
    AgentPolicyLoader,
    AnswerChunk,
    AnswerRequest,
)
from app.modules.answer_engine.prompts.grounded import (
    build_grounded_messages,
    select_not_sure_reply,
)
from app.modules.answer_engine.rerank import rerank_chunks
from app.modules.answer_engine.retrieval import RetrievedChunk, hybrid_search
from app.providers.base import LLM, ChatMessage, Embedder, ProviderError, Reranker
from app.providers.registry import get_providers

_logger = get_logger(__name__)
_SENTENCE_END_RE = re.compile(r"(?<=[.!?।\n])\s+")

# TODO(#38): Must be done before v0.1 release (AGENTS.md rule 6): return cosine and
# trigram similarity from retrieval.sql and skip the LLM when both fall below thresholds
# tuned in the F11 benchmark. RRF alone only reflects rank (rank 1 is ~0.0164) and does
# NOT filter unrelated questions when a workspace has approved chunks.
DEFAULT_MIN_RRF_SCORE = 0.015
"""Rank-only RRF floor; does not filter unrelated questions until F11 similarity cutoffs land."""


@runtime_checkable
class ChunkRetriever(Protocol):
    """Retrieval dependency for GroundedAnswerEngine."""

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]: ...


class PostgresRetriever:
    """Runs single-query hybrid search inside a tenant-scoped Postgres session."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        *,
        top_k: int = 8,
    ) -> None:
        self._session_factory = session_factory
        self._top_k = top_k

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]:
        async with tenant_session(workspace_id, session_factory=self._session_factory) as session:
            return await hybrid_search(
                session,
                workspace_id=workspace_id,
                query_text=query_text,
                query_embedding=query_embedding,
                release_version=release_version,
                top_k=self._top_k,
            )


async def _stream_static_reply(
    reply_text: str,
    *,
    channel: Literal["chat", "voice"],
    sources: tuple[str, ...] = (),
) -> AsyncIterator[AnswerChunk]:
    """Stream a safe fallback or cached/fact reply word-by-word (chat) or by sentence (voice)."""
    parts = _SENTENCE_END_RE.split(reply_text) if channel == "voice" else reply_text.split(" ")
    non_empty = [part for part in parts if part]
    for idx, part in enumerate(non_empty):
        prefix = "" if idx == 0 else " "
        is_final = idx == len(non_empty) - 1
        yield AnswerChunk(
            text=f"{prefix}{part}",
            is_final=is_final,
            sources=sources if is_final else (),
        )


async def _cancel_tasks(*tasks: asyncio.Task[object]) -> None:
    """Cancel and drain pending tasks so asyncio never logs destroyed-task warnings."""
    for task in tasks:
        if not task.done():
            task.cancel()
    for task in tasks:
        if task.cancelled() or not task.done():
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task


def _split_complete_sentences(buffer: str) -> tuple[list[str], str]:
    """Split complete sentences from buffer, returning (sentences, remainder)."""
    parts = _SENTENCE_END_RE.split(buffer)
    if len(parts) <= 1:
        return [], buffer
    return parts[:-1], parts[-1]


class GroundedAnswerEngine:
    """Streams answers grounded in approved workspace chunks, else offers handoff."""

    def __init__(
        self,
        *,
        embedder: Embedder | None = None,
        llm: LLM | None = None,
        retriever: ChunkRetriever | None = None,
        min_rrf_score: float = DEFAULT_MIN_RRF_SCORE,
        trace_sink: TraceSink | None = None,
        cache: AnswerCache | None = None,
        fact_lookup: FactLookup | None = None,
        semantic_cache_threshold: float = 0.92,
        reranker: Reranker | None = None,
        reranker_timeout_ms: int | None = None,
        policy_loader: AgentPolicyLoader | None = None,
    ) -> None:
        providers = get_providers()
        self._embedder = embedder or providers.embedder
        self._llm = llm or providers.llm
        self._retriever = retriever or PostgresRetriever()
        self._min_rrf_score = min_rrf_score
        self._trace_sink = trace_sink or LangfuseSink()
        self._cache = cache or NoOpAnswerCache()
        self._fact_lookup = fact_lookup or NoOpFactLookup()
        self._semantic_cache_threshold = semantic_cache_threshold
        self._reranker = reranker or providers.reranker
        self._reranker_timeout_ms = (
            reranker_timeout_ms
            if reranker_timeout_ms is not None
            else get_settings().reranker_timeout_ms
        )
        self._policy_loader = policy_loader

    async def aclose(self) -> None:
        """Flush pending trace uploads and close tracer resources."""
        aclose = getattr(self._trace_sink, "aclose", None)
        if callable(aclose):
            await aclose()

    async def stream_answer(self, request: AnswerRequest) -> AsyncIterator[AnswerChunk]:
        """Embed, retrieve approved chunks, and stream a grounded reply or 'not sure'."""
        trace = AnswerTrace(
            workspace_id=request.workspace_id,
            channel=request.channel,
            sink=self._trace_sink,
        )
        outcome = "grounded"
        chunk_count = 0
        rerank_status: str | None = None

        async def _check_exact_cache() -> tuple[str, tuple[str, ...]] | None:
            try:
                with trace.span("cache"):
                    hit = await self._cache.get_exact(
                        request.workspace_id,
                        request.release_version,
                        request.question,
                    )
            except Exception as exc:  # noqa: BLE001 - cache failure must behave as a miss
                _logger.warning(
                    "cache_exact_failed",
                    workspace_id=str(request.workspace_id),
                    error=str(exc),
                )
                return None
            if hit is None:
                return None
            return (hit.answer_text, hit.sources)

        async def _check_facts() -> tuple[str, tuple[str, ...]] | None:
            try:
                with trace.span("fact_lookup"):
                    match = await self._fact_lookup.lookup(
                        request.workspace_id,
                        request.question,
                        request.release_version,
                    )
            except Exception as exc:  # noqa: BLE001 - fact lookup failure must behave as a miss
                _logger.warning(
                    "fact_lookup_failed",
                    workspace_id=str(request.workspace_id),
                    error=str(exc),
                )
                return None
            if match is None:
                return None
            return (match.answer_text, match.sources)

        async def _embed_question() -> list[float]:
            with trace.span("embed"):
                [query_embedding] = await self._embedder.embed([request.question])
            return query_embedding

        use_shortcuts = not request.history
        exact_task: asyncio.Task[tuple[str, tuple[str, ...]] | None] | None = (
            asyncio.create_task(_check_exact_cache()) if use_shortcuts else None
        )
        fact_task: asyncio.Task[tuple[str, tuple[str, ...]] | None] | None = (
            asyncio.create_task(_check_facts()) if use_shortcuts else None
        )
        embed_task = asyncio.create_task(_embed_question())
        semantic_task: asyncio.Task[tuple[str, tuple[str, ...]] | None] | None = None
        retrieve_task: asyncio.Task[list[RetrievedChunk]] | None = None
        try:
            # 1. Exact cache hit wins first and cancels remaining work (ADR-0011).
            if exact_task is not None:
                exact_hit = await exact_task
                if exact_hit is not None:
                    outcome = "cache_exact_hit"
                    async for chunk in _stream_static_reply(
                        exact_hit[0],
                        channel=request.channel,
                        sources=exact_hit[1],
                    ):
                        yield chunk
                    return

            # 2. Structured approved-fact hit skips LLM and cancels embed/retrieve.
            if fact_task is not None:
                fact_hit = await fact_task
                if fact_hit is not None:
                    outcome = "fact_hit"
                    async for chunk in _stream_static_reply(
                        fact_hit[0],
                        channel=request.channel,
                        sources=fact_hit[1],
                    ):
                        yield chunk
                    return

            # 3. Embed finished or awaited; run semantic cache and hybrid retrieval in parallel.
            try:
                query_embedding = await embed_task

                async def _check_semantic_cache() -> tuple[str, tuple[str, ...]] | None:
                    try:
                        with trace.span("cache_semantic"):
                            hit = await self._cache.get_semantic(
                                request.workspace_id,
                                request.release_version,
                                query_embedding,
                                threshold=self._semantic_cache_threshold,
                            )
                    except Exception as exc:  # noqa: BLE001 - cache failure behaves as a miss
                        _logger.warning(
                            "cache_semantic_failed",
                            workspace_id=str(request.workspace_id),
                            error=str(exc),
                        )
                        return None
                    if hit is None:
                        return None
                    return (hit.answer_text, hit.sources)

                async def _retrieve_chunks() -> list[RetrievedChunk]:
                    with trace.span("retrieve"):
                        return await self._retriever.retrieve(
                            request.workspace_id,
                            request.question,
                            query_embedding,
                            request.release_version,
                        )

                semantic_task = (
                    asyncio.create_task(_check_semantic_cache()) if use_shortcuts else None
                )
                retrieve_task = asyncio.create_task(_retrieve_chunks())

                if semantic_task is not None:
                    semantic_hit = await semantic_task
                    if semantic_hit is not None:
                        outcome = "cache_semantic_hit"
                        async for chunk in _stream_static_reply(
                            semantic_hit[0],
                            channel=request.channel,
                            sources=semantic_hit[1],
                        ):
                            yield chunk
                        return

                chunks = await retrieve_task
            except ProviderError as exc:
                outcome = "retrieval_error"
                _logger.warning(
                    "answer_retrieval_failed",
                    workspace_id=str(request.workspace_id),
                    provider=exc.provider,
                    error=str(exc),
                )
                async for chunk in _stream_static_reply(
                    select_not_sure_reply(request.question),
                    channel=request.channel,
                ):
                    yield chunk
                return

            chunk_count = len(chunks)
            best_score = max((c.rrf_score for c in chunks), default=0.0)
            if not chunks or best_score < self._min_rrf_score:
                outcome = "not_sure"
                _logger.info(
                    "answer_not_sure_fallback",
                    workspace_id=str(request.workspace_id),
                    reason="no_approved_match",
                )
                async for chunk in _stream_static_reply(
                    select_not_sure_reply(request.question),
                    channel=request.channel,
                ):
                    yield chunk
                return

            with trace.span("rerank"):
                rerank_result = await rerank_chunks(
                    self._reranker,
                    request.question,
                    chunks,
                    timeout_ms=self._reranker_timeout_ms,
                )
            chunks = rerank_result.chunks
            rerank_status = rerank_result.status

            vertical = request.vertical
            rules = request.rules
            restricted_topics = request.restricted_topics
            handoff_triggers = request.handoff_triggers
            if not rules and self._policy_loader is not None:
                policy = await self._policy_loader(request.workspace_id)
                vertical = policy.vertical
                rules = policy.rules
                restricted_topics = policy.restricted_topics
                handoff_triggers = policy.handoff_triggers

            source_ids = tuple(dict.fromkeys(str(c.source_id) for c in chunks))
            messages = build_grounded_messages(
                request.question,
                chunks,
                history=request.history,
                channel=request.channel,
                vertical=vertical,
                rules=rules,
                restricted_topics=restricted_topics,
                handoff_triggers=handoff_triggers,
            )

            sent_any = False
            try:
                trace.mark_llm_start()
                stream = (
                    self._stream_voice_sentences(messages, source_ids, trace)
                    if request.channel == "voice"
                    else self._stream_chat_tokens(messages, source_ids, trace)
                )
                async for chunk in stream:
                    if chunk.text:
                        sent_any = True
                        trace.mark_first_token()
                    yield chunk
            except ProviderError as exc:
                outcome = "provider_error"
                _logger.warning(
                    "answer_provider_failed",
                    workspace_id=str(request.workspace_id),
                    provider=exc.provider,
                    error=str(exc),
                )
                fallback = select_not_sure_reply(request.question)
                if not sent_any:
                    async for chunk in _stream_static_reply(fallback, channel=request.channel):
                        yield chunk
                else:
                    # Never glue "not sure" onto a half-streamed word; emit a separate block.
                    yield AnswerChunk(text=f"\n\n{fallback}", is_final=True, sources=())
        finally:
            pending = [
                t
                for t in (exact_task, fact_task, embed_task, semantic_task, retrieve_task)
                if t is not None
            ]
            await _cancel_tasks(*pending)
            trace.finish(
                outcome=outcome,
                chunk_count=chunk_count,
                rerank_status=rerank_status,
            )

    async def _stream_chat_tokens(
        self,
        messages: Sequence[ChatMessage],
        source_ids: tuple[str, ...],
        trace: AnswerTrace,
    ) -> AsyncIterator[AnswerChunk]:
        emitted_final = False
        llm_start = datetime.now(UTC)
        llm_wait_ms = 0.0
        iterator = self._llm.stream(messages).__aiter__()
        try:
            while True:
                t0 = time.perf_counter()
                try:
                    token = await iterator.__anext__()
                except StopAsyncIteration:
                    break
                finally:
                    llm_wait_ms += (time.perf_counter() - t0) * 1000.0
                if token.is_final:
                    emitted_final = True
                    yield AnswerChunk(text=token.text, is_final=True, sources=source_ids)
                else:
                    yield AnswerChunk(text=token.text, is_final=False, sources=())
            if not emitted_final:
                yield AnswerChunk(text="", is_final=True, sources=source_ids)
        finally:
            trace.record_span("llm_stream", llm_start, datetime.now(UTC), llm_wait_ms)

    async def _stream_voice_sentences(
        self,
        messages: Sequence[ChatMessage],
        source_ids: tuple[str, ...],
        trace: AnswerTrace,
    ) -> AsyncIterator[AnswerChunk]:
        buffer = ""
        sent_first = False
        llm_start = datetime.now(UTC)
        llm_wait_ms = 0.0
        iterator = self._llm.stream(messages).__aiter__()
        try:
            while True:
                t0 = time.perf_counter()
                try:
                    token = await iterator.__anext__()
                except StopAsyncIteration:
                    break
                finally:
                    llm_wait_ms += (time.perf_counter() - t0) * 1000.0
                buffer += token.text
                sentences, buffer = _split_complete_sentences(buffer)
                for sentence in sentences:
                    if sentence.strip():
                        prefix = " " if sent_first else ""
                        sent_first = True
                        yield AnswerChunk(
                            text=f"{prefix}{sentence.strip()}",
                            is_final=False,
                            sources=(),
                        )
            remainder = buffer.strip()
            prefix = " " if (sent_first and remainder) else ""
            yield AnswerChunk(
                text=f"{prefix}{remainder}" if remainder else "",
                is_final=True,
                sources=source_ids,
            )
        finally:
            trace.record_span("llm_stream", llm_start, datetime.now(UTC), llm_wait_ms)
