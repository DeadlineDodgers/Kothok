"""Lightweight hot-path span tracing and Langfuse ingestion (F4-4, NFR-P-02, NFR-P-03)."""

from __future__ import annotations

import asyncio
import base64
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

import httpx

from app.core.config import Settings, get_settings
from app.core.db import uuid7
from app.core.logging import get_logger

_logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SpanRecord:
    """One measured step inside an Answer Engine trace."""

    name: str
    start_time: datetime
    end_time: datetime
    duration_ms: float


@dataclass(slots=True)
class TraceSummary:
    """Completed Answer Engine trace with per-step durations."""

    trace_id: str
    workspace_id: str
    channel: str
    total_ms: float
    own_ms: float
    spans: list[SpanRecord] = field(default_factory=list)
    metadata: dict[str, object] = field(default_factory=dict)

    def span_ms(self, name: str) -> float | None:
        """Return duration_ms for the first span with the given name, if any."""
        for span in self.spans:
            if span.name == name:
                return span.duration_ms
        return None


@runtime_checkable
class TraceSink(Protocol):
    """Receives completed traces without blocking the hot path."""

    def emit(self, summary: TraceSummary) -> None: ...


class LangfuseSink:
    """Non-blocking Langfuse Cloud ingestion sink sharing one httpx.AsyncClient."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self._host = cfg.langfuse_host.rstrip("/")
        self._public_key = cfg.langfuse_public_key
        self._secret_key = cfg.langfuse_secret_key
        self._client = client
        self._owns_client = client is None
        self._pending: set[asyncio.Task[None]] = set()

    @property
    def enabled(self) -> bool:
        return bool(self._host and self._public_key and self._secret_key)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=2.0)
        return self._client

    def build_payload(self, summary: TraceSummary) -> dict[str, object]:
        """Build a Langfuse `/api/public/ingestion` batch payload."""
        now_iso = datetime.now(UTC).isoformat()
        batch: list[dict[str, object]] = [
            {
                "id": str(uuid7()),
                "type": "trace-create",
                "timestamp": now_iso,
                "body": {
                    "id": summary.trace_id,
                    "name": "answer_engine.stream_answer",
                    "userId": summary.workspace_id,
                    "metadata": {
                        "workspace_id": summary.workspace_id,
                        "channel": summary.channel,
                        "total_ms": round(summary.total_ms, 3),
                        "own_ms": round(summary.own_ms, 3),
                        **summary.metadata,
                    },
                },
            }
        ]
        for span in summary.spans:
            batch.append(
                {
                    "id": str(uuid7()),
                    "type": "span-create",
                    "timestamp": now_iso,
                    "body": {
                        "id": str(uuid7()),
                        "traceId": summary.trace_id,
                        "name": span.name,
                        "startTime": span.start_time.isoformat(),
                        "endTime": span.end_time.isoformat(),
                        "metadata": {"duration_ms": round(span.duration_ms, 3)},
                    },
                }
            )
        return {"batch": batch}

    async def send(self, summary: TraceSummary) -> None:
        """Send trace batch to Langfuse; errors are logged and never propagated."""
        if not self.enabled:
            return
        creds = base64.b64encode(f"{self._public_key}:{self._secret_key}".encode()).decode("ascii")
        try:
            response = await self._get_client().post(
                f"{self._host}/api/public/ingestion",
                json=self.build_payload(summary),
                headers={"Authorization": f"Basic {creds}"},
            )
            if response.status_code >= 400:
                _logger.warning(
                    "langfuse_ingestion_rejected",
                    status_code=response.status_code,
                    trace_id=summary.trace_id,
                )
        except Exception as exc:  # noqa: BLE001 - tracing must never break the hot path
            _logger.warning("langfuse_ingestion_failed", trace_id=summary.trace_id, error=str(exc))

    def emit(self, summary: TraceSummary) -> None:
        """Log structured latency metrics and schedule Langfuse upload if configured."""
        _logger.info(
            "answer_engine_trace",
            trace_id=summary.trace_id,
            workspace_id=summary.workspace_id,
            channel=summary.channel,
            embed_ms=round(summary.span_ms("embed") or 0.0, 2),
            retrieve_ms=round(summary.span_ms("retrieve") or 0.0, 2),
            llm_first_token_ms=round(summary.span_ms("llm_first_token") or 0.0, 2),
            own_ms=round(summary.own_ms, 2),
            total_ms=round(summary.total_ms, 2),
        )
        if not self.enabled:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        task = loop.create_task(self.send(summary))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def aclose(self, *, timeout: float = 2.0) -> None:  # noqa: ASYNC109
        """Wait briefly for pending uploads and close the shared HTTP client."""
        if self._pending:
            _, pending = await asyncio.wait(list(self._pending), timeout=timeout)
            for task in pending:
                task.cancel()
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None


class InMemoryTraceSink:
    """Collects completed TraceSummary objects for tests and benchmarks."""

    def __init__(self) -> None:
        self.traces: list[TraceSummary] = []

    def emit(self, summary: TraceSummary) -> None:
        self.traces.append(summary)


class AnswerTrace:
    """Measures step durations for a single Answer Engine turn."""

    def __init__(
        self,
        *,
        workspace_id: uuid.UUID,
        channel: str,
        sink: TraceSink,
    ) -> None:
        self.trace_id = str(uuid7())
        self._workspace_id = str(workspace_id)
        self._channel = channel
        self._sink = sink
        self._t0 = time.perf_counter()
        self._spans: list[SpanRecord] = []
        self._metadata: dict[str, object] = {}
        self._llm_started_at: float | None = None
        self._llm_start_dt: datetime | None = None
        self._recorded_first_token = False

    @contextmanager
    def span(self, name: str) -> Iterator[None]:
        """Measure synchronous or async block duration around an awaited step."""
        start_dt = datetime.now(UTC)
        t_start = time.perf_counter()
        try:
            yield
        finally:
            t_end = time.perf_counter()
            self._spans.append(
                SpanRecord(
                    name=name,
                    start_time=start_dt,
                    end_time=datetime.now(UTC),
                    duration_ms=(t_end - t_start) * 1000.0,
                )
            )

    def record_span(
        self,
        name: str,
        start_time: datetime,
        end_time: datetime,
        duration_ms: float,
    ) -> None:
        """Record an externally accumulated span (such as LLM wait time)."""
        self._spans.append(
            SpanRecord(
                name=name,
                start_time=start_time,
                end_time=end_time,
                duration_ms=duration_ms,
            )
        )

    def mark_llm_start(self) -> None:
        """Record when LLM streaming begins so first-token latency can be measured."""
        self._llm_started_at = time.perf_counter()
        self._llm_start_dt = datetime.now(UTC)

    def mark_first_token(self) -> None:
        """Record the `llm_first_token` span once on the first non-empty token."""
        if self._recorded_first_token or self._llm_started_at is None or self._llm_start_dt is None:
            return
        self._recorded_first_token = True
        elapsed_ms = (time.perf_counter() - self._llm_started_at) * 1000.0
        self._spans.append(
            SpanRecord(
                name="llm_first_token",
                start_time=self._llm_start_dt,
                end_time=datetime.now(UTC),
                duration_ms=elapsed_ms,
            )
        )

    def finish(self, **metadata: object) -> TraceSummary:
        """Finalize the trace, compute own processing time (NFR-P-03), and emit it."""
        total_ms = (time.perf_counter() - self._t0) * 1000.0
        model_ms = sum(
            s.duration_ms for s in self._spans if s.name in {"embed", "llm_stream", "rerank"}
        )
        own_ms = max(0.0, total_ms - model_ms)
        self._metadata.update(metadata)
        summary = TraceSummary(
            trace_id=self.trace_id,
            workspace_id=self._workspace_id,
            channel=self._channel,
            total_ms=total_ms,
            own_ms=own_ms,
            spans=list(self._spans),
            metadata=dict(self._metadata),
        )
        self._sink.emit(summary)
        return summary
