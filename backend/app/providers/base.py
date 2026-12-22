"""Shared AI provider protocols, data types, and errors (architecture.md §6.9)."""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable


class ProviderError(Exception):
    """Base error raised by a model provider adapter."""

    def __init__(self, provider: str, message: str) -> None:
        self.provider = provider
        super().__init__(f"{provider}: {message}")


class ProviderTimeoutError(ProviderError):
    """Raised when a model provider exceeds its configured timeout."""


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """One message in an LLM prompt."""

    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class TokenChunk:
    """One streamed token (or final usage chunk) from an LLM."""

    text: str
    is_final: bool = False


@dataclass(frozen=True, slots=True)
class TranscriptChunk:
    """One interim or final speech-to-text chunk."""

    text: str
    is_final: bool
    language: str = "bn"


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """One synthesized audio chunk from text-to-speech."""

    data: bytes
    sample_rate: int = 16000
    is_final: bool = False


@runtime_checkable
class LLM(Protocol):
    """Streaming text generation interface."""

    def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int = 512,
        timeout: float = 15.0,
    ) -> AsyncIterator[TokenChunk]: ...


@runtime_checkable
class Embedder(Protocol):
    """Text embedding interface (local ONNX on hot path, batch in worker)."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


@runtime_checkable
class Reranker(Protocol):
    """Time-bounded passage reranker interface.

    Implementations wrapping a local CPU model must run inference in a worker
    thread (e.g. ``asyncio.to_thread``) so they do not block the event loop and
    ``asyncio.wait_for`` can enforce the timeout.
    """

    async def rerank(
        self,
        query: str,
        docs: Sequence[str],
        *,
        timeout: float = 0.12,  # noqa: ASYNC109
    ) -> list[float]: ...


@runtime_checkable
class STT(Protocol):
    """Streaming speech-to-text interface."""

    def stream_transcripts(
        self,
        audio_chunks: AsyncIterator[bytes],
        *,
        language: str = "bn",
        phrase_hints: Sequence[str] = (),
    ) -> AsyncIterator[TranscriptChunk]: ...


@runtime_checkable
class TTS(Protocol):
    """Streaming text-to-speech interface."""

    def synthesize(
        self,
        text_chunks: AsyncIterator[str],
        *,
        voice: str = "bn-BD-default",
    ) -> AsyncIterator[AudioChunk]: ...
