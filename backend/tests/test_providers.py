"""Unit tests for provider protocols, fake providers, and registry."""

from collections.abc import AsyncIterator

import pytest

from app.providers import (
    LLM,
    STT,
    TTS,
    ChatMessage,
    Embedder,
    FakeEmbedder,
    FakeLLM,
    FakeReranker,
    FakeSTT,
    FakeTTS,
    ProviderError,
    ProviderTimeoutError,
    Reranker,
    get_providers,
)


async def _empty_audio() -> AsyncIterator[bytes]:
    if False:
        yield b""


async def _sample_audio() -> AsyncIterator[bytes]:
    yield b"\x00\x01"
    yield b"\x02\x03"


async def _sample_text() -> AsyncIterator[str]:
    yield "স্বাগতম।"


def test_fake_providers_implement_protocols() -> None:
    bundle = get_providers()
    assert isinstance(bundle.llm, LLM)
    assert isinstance(bundle.embedder, Embedder)
    assert isinstance(bundle.reranker, Reranker)
    assert isinstance(bundle.stt, STT)
    assert isinstance(bundle.tts, TTS)


async def test_fake_llm_streams_tokens_and_supports_timeout_error() -> None:
    llm = FakeLLM(response_text="হ্যালো কথক")
    chunks = [
        chunk async for chunk in llm.stream([ChatMessage(role="user", content="hi")], timeout=5.0)
    ]
    assert "".join(c.text for c in chunks) == "হ্যালো কথক"
    assert chunks[-1].is_final is True

    with pytest.raises(ProviderTimeoutError):
        async for _ in llm.stream([ChatMessage(role="user", content="hi")], timeout=0.0):
            pass

    failing = FakeLLM(fail_with=ProviderError("fake-llm", "quota exceeded"))
    with pytest.raises(ProviderError, match="quota exceeded"):
        async for _ in failing.stream([ChatMessage(role="user", content="hi")]):
            pass


async def test_fake_embedder_and_reranker() -> None:
    embedder = FakeEmbedder(dimensions=4)
    vectors = await embedder.embed(["কথক", "kothok"])
    assert len(vectors) == 2
    assert all(len(v) == 4 for v in vectors)

    reranker = FakeReranker()
    scores = await reranker.rerank("delivery", ["doc1", "doc2", "doc3"])
    assert scores == sorted(scores, reverse=True)
    assert await reranker.rerank("delivery", []) == []

    with pytest.raises(ProviderTimeoutError):
        await reranker.rerank("delivery", ["doc1"], timeout=0.0)


async def test_fake_stt_and_tts_streams() -> None:
    stt = FakeSTT(transcript="দাম কত?")
    transcripts = [t async for t in stt.stream_transcripts(_sample_audio(), language="bn")]
    assert len(transcripts) == 1
    assert transcripts[0].text == "দাম কত?"
    assert transcripts[0].is_final is True

    tts = FakeTTS()
    audio_chunks = [a async for a in tts.synthesize(_sample_text())]
    assert len(audio_chunks) == 2
    assert audio_chunks[0].data == "স্বাগতম।".encode()
    assert audio_chunks[-1].is_final is True

    empty_stt = FakeSTT(transcript="")
    assert len([t async for t in empty_stt.stream_transcripts(_empty_audio())]) == 1
