"""Deterministic fake providers for unit tests and CI (AGENTS.md §7)."""

from collections.abc import AsyncIterator, Sequence

from app.providers.base import (
    AudioChunk,
    ChatMessage,
    ProviderError,
    ProviderTimeoutError,
    TokenChunk,
    TranscriptChunk,
)


class FakeLLM:
    """Deterministic streaming LLM for tests without network or API keys."""

    def __init__(
        self,
        *,
        response_text: str = "আমি নিশ্চিত নই, আপনাকে একজন প্রতিনিধির সাথে যুক্ত করছি।",
        fail_with: ProviderError | None = None,
    ) -> None:
        self._response_text = response_text
        self._fail_with = fail_with

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int = 512,
        timeout: float = 15.0,  # noqa: ASYNC109
    ) -> AsyncIterator[TokenChunk]:
        if timeout <= 0:
            raise ProviderTimeoutError("fake-llm", "timeout must be positive")
        if self._fail_with is not None:
            raise self._fail_with
        _ = messages
        words = self._response_text.split(" ")
        for idx, word in enumerate(words):
            if idx >= max_tokens:
                break
            prefix = "" if idx == 0 else " "
            yield TokenChunk(text=f"{prefix}{word}", is_final=idx == len(words) - 1)


class FakeEmbedder:
    """Deterministic fixed-dimension embedder for tests."""

    def __init__(self, *, dimensions: int = 8) -> None:
        self._dimensions = dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            seed = float((sum(ord(ch) for ch in text) % 97) + 1) / 100.0
            vectors.append([seed for _ in range(self._dimensions)])
        return vectors


class FakeReranker:
    """Deterministic reranker that scores documents in descending order."""

    def __init__(self, *, fail_with: ProviderError | None = None) -> None:
        self._fail_with = fail_with

    async def rerank(
        self,
        query: str,
        docs: Sequence[str],
        *,
        timeout: float = 0.12,  # noqa: ASYNC109
    ) -> list[float]:
        _ = query
        if timeout <= 0:
            raise ProviderTimeoutError("fake-reranker", "rerank timed out")
        if self._fail_with is not None:
            raise self._fail_with
        count = len(docs)
        if count == 0:
            return []
        return [round(1.0 - (idx / count), 4) for idx in range(count)]


class FakeSTT:
    """Deterministic streaming STT returning one final Bangla transcript."""

    def __init__(self, *, transcript: str = "ঢাকার ভিতরে ডেলিভারি চার্জ কত?") -> None:
        self._transcript = transcript

    async def stream_transcripts(
        self,
        audio_chunks: AsyncIterator[bytes],
        *,
        language: str = "bn",
        phrase_hints: Sequence[str] = (),
    ) -> AsyncIterator[TranscriptChunk]:
        _ = phrase_hints
        async for _chunk in audio_chunks:
            pass
        yield TranscriptChunk(text=self._transcript, is_final=True, language=language)


class FakeTTS:
    """Deterministic streaming TTS returning one silent PCM-like byte chunk per text chunk."""

    async def synthesize(
        self,
        text_chunks: AsyncIterator[str],
        *,
        voice: str = "bn-BD-default",
    ) -> AsyncIterator[AudioChunk]:
        _ = voice
        buffered: list[str] = []
        async for chunk in text_chunks:
            buffered.append(chunk)
            yield AudioChunk(data=chunk.encode("utf-8"), is_final=False)
        if not buffered:
            yield AudioChunk(data=b"", is_final=True)
        else:
            yield AudioChunk(data=b"", is_final=True)
