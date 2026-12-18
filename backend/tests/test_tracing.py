"""Unit tests for Answer Engine hot-path tracing and Langfuse sink (F4-4)."""

import json
import uuid
from collections.abc import Sequence

import httpx

from app.core.config import Settings
from app.core.db import uuid7
from app.core.tracing import AnswerTrace, InMemoryTraceSink, LangfuseSink
from app.modules.answer_engine.engine import GroundedAnswerEngine
from app.modules.answer_engine.interface import AnswerRequest
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers.fakes import FakeEmbedder, FakeLLM


class _FakeRetriever:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self._chunks = chunks

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]:
        _ = (workspace_id, query_text, query_embedding, release_version)
        return list(self._chunks)


async def test_grounded_engine_emits_embed_retrieve_and_first_token_spans() -> None:
    sink = InMemoryTraceSink()
    chunk = RetrievedChunk(
        id=uuid7(),
        source_id=uuid7(),
        source_page_id=None,
        content="Dhaka delivery costs 60 BDT.",
        heading_path="Delivery",
        vec_rank=1,
        trgm_rank=1,
        rrf_score=0.032,
    )
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=FakeLLM(response_text="৬০ টাকা।"),
        retriever=_FakeRetriever([chunk]),
        trace_sink=sink,
    )

    _ = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(workspace_id=uuid7(), question="Delivery cost?", release_version=1)
        )
    ]

    assert len(sink.traces) == 1
    trace = sink.traces[0]
    span_names = {s.name for s in trace.spans}
    assert {"embed", "retrieve", "llm_first_token", "llm_stream"} <= span_names
    assert trace.metadata["outcome"] == "grounded"
    assert trace.metadata["chunk_count"] == 1
    assert trace.own_ms >= 0.0


async def test_not_sure_path_emits_embed_and_retrieve_only() -> None:
    sink = InMemoryTraceSink()
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=FakeLLM(response_text="unused"),
        retriever=_FakeRetriever([]),
        trace_sink=sink,
    )

    _ = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(workspace_id=uuid7(), question="Unknown?", release_version=1)
        )
    ]

    assert len(sink.traces) == 1
    trace = sink.traces[0]
    span_names = {s.name for s in trace.spans}
    assert {"embed", "retrieve"} <= span_names
    assert "llm_first_token" not in span_names
    assert trace.metadata["outcome"] == "not_sure"


async def test_langfuse_sink_posts_batch_and_swallows_errors() -> None:
    captured: list[tuple[str, dict[str, object], str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured.append((str(request.url), body, request.headers.get("authorization", "")))
        return httpx.Response(207, json={"successes": []})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    settings = Settings(
        langfuse_host="https://cloud.langfuse.example",
        langfuse_public_key="pk-test",
        langfuse_secret_key="sk-test",
    )
    sink = LangfuseSink(settings=settings, client=client)

    mem_sink = InMemoryTraceSink()
    trace = AnswerTrace(workspace_id=uuid7(), channel="chat", sink=mem_sink)
    with trace.span("embed"):
        pass
    trace.mark_llm_start()
    trace.mark_first_token()
    summary = trace.finish(outcome="grounded")

    await sink.send(summary)
    assert len(captured) == 1
    url, payload, auth = captured[0]
    assert url == "https://cloud.langfuse.example/api/public/ingestion"
    assert auth.startswith("Basic ")
    batch = payload["batch"]
    assert isinstance(batch, list)
    assert batch[0]["type"] == "trace-create"

    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    failing_client = httpx.AsyncClient(transport=httpx.MockTransport(failing_handler))
    failing_sink = LangfuseSink(settings=settings, client=failing_client)
    await failing_sink.send(summary)
    await client.aclose()
    await failing_client.aclose()
