"""Unit tests for conditional reranking with skip and timeout fallback (F4-6, FR-4.05)."""

import asyncio
import uuid
from collections.abc import AsyncIterator, Sequence

from app.core.db import uuid7
from app.core.tracing import InMemoryTraceSink
from app.modules.answer_engine.cache import CachedAnswer, InMemoryAnswerCache
from app.modules.answer_engine.engine import GroundedAnswerEngine
from app.modules.answer_engine.interface import AnswerRequest
from app.modules.answer_engine.rerank import is_clear_winner, rerank_chunks
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers.base import ChatMessage, ProviderError, ProviderTimeoutError, TokenChunk
from app.providers.fakes import FakeEmbedder, FakeLLM


def _chunk(
    content: str,
    rrf_score: float,
    *,
    source_id: uuid.UUID | None = None,
    heading_path: str | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        id=uuid7(),
        source_id=source_id or uuid7(),
        source_page_id=None,
        content=content,
        heading_path=heading_path,
        vec_rank=1,
        trgm_rank=None,
        rrf_score=rrf_score,
    )


class _ScoringReranker:
    def __init__(self, scores: Sequence[float], *, delay: float = 0.0) -> None:
        self._scores = list(scores)
        self._delay = delay
        self.called = False
        self.seen_docs: list[str] = []

    async def rerank(
        self,
        query: str,
        docs: Sequence[str],
        *,
        timeout: float = 0.12,  # noqa: ASYNC109
    ) -> list[float]:
        _ = (query, timeout)
        self.called = True
        self.seen_docs = list(docs)
        if self._delay > 0:
            await asyncio.sleep(self._delay)
        return list(self._scores)


class _FailingReranker:
    def __init__(self, exc: Exception) -> None:
        self._exc = exc

    async def rerank(
        self,
        query: str,
        docs: Sequence[str],
        *,
        timeout: float = 0.12,  # noqa: ASYNC109
    ) -> list[float]:
        _ = (query, docs, timeout)
        raise self._exc


class _StaticRetriever:
    def __init__(self, chunks: Sequence[RetrievedChunk]) -> None:
        self._chunks = list(chunks)

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]:
        _ = (workspace_id, query_text, query_embedding, release_version)
        return list(self._chunks)


class _RecordingLLM(FakeLLM):
    def __init__(self) -> None:
        super().__init__(response_text="Grounded reply.")
        self.seen_prompts: list[str] = []

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int = 512,
        timeout: float = 15.0,  # noqa: ASYNC109
    ) -> AsyncIterator[TokenChunk]:
        self.seen_prompts.append(messages[-1].content)
        async for chunk in super().stream(messages, max_tokens=max_tokens, timeout=timeout):
            yield chunk


async def test_reranker_reorders_top_chunks_and_preserves_tail() -> None:
    c1 = _chunk("First RRF", 0.020)
    c2 = _chunk("Second RRF (best match)", 0.019)
    c3 = _chunk("Tail chunk", 0.010)
    reranker = _ScoringReranker([0.2, 0.95])

    result = await rerank_chunks(reranker, "best match?", [c1, c2, c3], top_n=2, timeout_ms=120)

    assert reranker.called is True
    assert result.status == "reranked"
    assert [c.content for c in result.chunks] == [
        "Second RRF (best match)",
        "First RRF",
        "Tail chunk",
    ]


async def test_reranker_skips_when_single_or_clear_winner() -> None:
    c1 = _chunk("Clear winner", 0.033)
    c2 = _chunk("Weak second", 0.016)
    assert is_clear_winner([c1]) is True
    assert is_clear_winner([c1, c2], ratio=1.5) is True

    reranker = _ScoringReranker([0.1, 0.9])
    single_res = await rerank_chunks(reranker, "q", [c1])
    clear_res = await rerank_chunks(reranker, "q", [c1, c2])

    assert reranker.called is False
    assert single_res.status == "skipped_single"
    assert clear_res.status == "skipped_clear_winner"
    assert clear_res.chunks == [c1, c2]


async def test_reranker_falls_back_to_rrf_on_timeout_and_error() -> None:
    c1 = _chunk("First RRF", 0.020)
    c2 = _chunk("Second RRF", 0.019)

    slow_reranker = _ScoringReranker([0.1, 0.9], delay=0.25)
    timeout_res = await rerank_chunks(slow_reranker, "q", [c1, c2], timeout_ms=20)
    assert timeout_res.status == "timeout_fallback"
    assert timeout_res.chunks == [c1, c2]

    err_reranker = _FailingReranker(ProviderTimeoutError("rerank", "timed out"))
    provider_timeout_res = await rerank_chunks(err_reranker, "q", [c1, c2], timeout_ms=120)
    assert provider_timeout_res.status == "timeout_fallback"

    bad_reranker = _FailingReranker(ProviderError("rerank", "unavailable"))
    err_res = await rerank_chunks(bad_reranker, "q", [c1, c2], timeout_ms=120)
    assert err_res.status == "error_fallback"
    assert err_res.chunks == [c1, c2]

    for unexpected in (RuntimeError("onnx crash"), ConnectionError("reset")):
        unexpected_reranker = _FailingReranker(unexpected)
        unexpected_res = await rerank_chunks(unexpected_reranker, "q", [c1, c2], timeout_ms=120)
        assert unexpected_res.status == "error_fallback"
        assert unexpected_res.chunks == [c1, c2]


async def test_reranker_includes_heading_path_with_content() -> None:
    c1 = _chunk("60 BDT", 0.020, heading_path="Delivery charge")
    c2 = _chunk("No heading", 0.019, heading_path=None)
    reranker = _ScoringReranker([0.9, 0.2])

    result = await rerank_chunks(reranker, "What is the delivery charge?", [c1, c2])

    assert result.status == "reranked"
    assert reranker.seen_docs == ["Delivery charge\n60 BDT", "No heading"]


async def test_engine_survives_unexpected_reranker_error() -> None:
    ws_id = uuid7()
    c1 = _chunk("First RRF", 0.020)
    c2 = _chunk("Second RRF", 0.019)
    sink = InMemoryTraceSink()
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=_RecordingLLM(),
        retriever=_StaticRetriever([c1, c2]),
        reranker=_FailingReranker(RuntimeError("model load failed")),
        trace_sink=sink,
    )

    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="Which chunk?",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]

    assert "".join(c.text for c in chunks) == "Grounded reply."
    assert sink.traces[0].metadata["rerank_status"] == "error_fallback"


async def test_engine_runs_reranker_in_chat_and_voice_and_skips_on_cache_hit() -> None:
    ws_id = uuid7()
    c1 = _chunk("First RRF", 0.020)
    c2 = _chunk("Best reranked chunk", 0.019)
    reranker = _ScoringReranker([0.1, 0.95])
    llm = _RecordingLLM()
    sink = InMemoryTraceSink()

    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=llm,
        retriever=_StaticRetriever([c1, c2]),
        reranker=reranker,
        reranker_timeout_ms=120,
        trace_sink=sink,
    )

    for channel in ("chat", "voice"):
        _ = [
            c
            async for c in engine.stream_answer(
                AnswerRequest(
                    workspace_id=ws_id,
                    question="Which chunk?",
                    release_version=1,
                    channel=channel,
                    rules=("Answer only from verified context.",),
                )
            )
        ]

    assert len(sink.traces) == 2
    assert sink.traces[0].span_ms("rerank") is not None
    assert sink.traces[0].metadata["rerank_status"] == "reranked"
    assert sink.traces[1].span_ms("rerank") is not None
    assert llm.seen_prompts[0].index("Best reranked chunk") < llm.seen_prompts[0].index("First RRF")

    # Cache hit never invokes the reranker (ADR-0012)
    cache = InMemoryAnswerCache()
    cache.put(
        ws_id,
        "Cached question",
        CachedAnswer(answer_text="Cached!", sources=("src-1",), release_from=1),
    )
    reranker_unused = _ScoringReranker([0.1, 0.9])
    cached_sink = InMemoryTraceSink()
    cached_engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=llm,
        retriever=_StaticRetriever([c1, c2]),
        cache=cache,
        reranker=reranker_unused,
        trace_sink=cached_sink,
    )
    _ = [
        c
        async for c in cached_engine.stream_answer(
            AnswerRequest(
                workspace_id=ws_id,
                question="Cached question",
                release_version=1,
                rules=("Answer only from verified context.",),
            )
        )
    ]
    assert reranker_unused.called is False
    assert cached_sink.traces[0].span_ms("rerank") is None
