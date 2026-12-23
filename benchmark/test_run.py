"""Tests for the benchmark runner with fake providers (F11-2)."""

import json
import sys
import wave
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from run import (
    best_wer,
    main,
    normalize_text,
    percentile,
    run_llm,
    run_retrieval,
    run_stt,
    run_tts,
    word_error_rate,
)

from app.providers import (
    AudioChunk,
    ChatMessage,
    FakeLLM,
    ProviderTimeoutError,
    TokenChunk,
    TranscriptChunk,
)

ITEMS: list[dict[str, Any]] = [
    {
        "id": "en-ec-1",
        "vertical": "ecommerce",
        "language": "en",
        "utterance": "Delivery charge?",
        "domain_terms": ["Delivery"],
        "expected_behaviour": "answer",
        "passage_id": "p-ec",
        "expected_answer": "60 taka",
        "stt_references": ["Delivery charge?"],
    },
    {
        "id": "en-bk-1",
        "vertical": "bank",
        "language": "en",
        "utterance": "Card fee?",
        "domain_terms": ["Card"],
        "expected_behaviour": "answer",
        "passage_id": "p-bk",
        "expected_answer": "500 taka",
        "stt_references": ["Card fee?"],
    },
]
PASSAGES = [
    {"id": "p-ec", "vertical": "ecommerce", "text": "Delivery is 60 taka."},
    {"id": "p-bk", "vertical": "bank", "text": "The card fee is 500 taka."},
]


class _FailsOnBank:
    """Answers shop questions, but times out on bank questions."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int = 512,
        timeout: float = 15.0,  # noqa: ASYNC109
    ) -> AsyncIterator[TokenChunk]:
        self.prompts.append(messages[-1].content)
        if "Card fee?" in messages[-1].content:
            raise ProviderTimeoutError("test-llm", "too slow")
        yield TokenChunk(text="60 taka", is_final=True)


async def test_one_failed_question_does_not_stop_the_run() -> None:
    llm = _FailsOnBank()
    report = await run_llm(llm, ITEMS, PASSAGES, repeat=2)

    assert (report["summary"]["runs"], report["summary"]["errors"]) == (4, 2)
    assert report["summary"]["first_token_ms"]["p50"] is not None
    shop, bank = report["results"]
    assert [run["answer"] for run in shop["runs"]] == ["60 taka", "60 taka"]
    assert bank["runs"][0]["error"] == "test-llm: too slow"
    # Each question gets the texts of its own vertical only.
    assert "Delivery is 60 taka." in llm.prompts[0]
    assert "The card fee is 500 taka." not in llm.prompts[0]


async def test_empty_answer_counts_as_an_error() -> None:
    report = await run_llm(FakeLLM(response_text=""), ITEMS[:1], PASSAGES, repeat=1)
    assert report["results"][0]["runs"][0]["error"] == "empty answer"
    assert report["summary"]["total_ms"] == {"p50": None, "p95": None}


def test_percentile_uses_the_nearest_rank() -> None:
    values = [float(n) for n in range(1, 21)]
    assert (percentile(values, 50), percentile(values, 95)) == (10.0, 19.0)
    assert percentile([], 50) is None


def test_text_normalisation_and_word_error_rate() -> None:
    assert normalize_text("  ঢাকার ৬০ টাকা। ") == "ঢাকার 60 টাকা"
    assert normalize_text("Don't STOP, please!") == "dont stop please"
    assert normalize_text("e-commerce COD/cash 10-15") == "e commerce cod cash 10 15"
    assert normalize_text("1,250 taka") == "1250 taka"
    assert normalize_text("১,২৫০ টাকা") == "1250 টাকা"
    assert word_error_rate("a b c", "a x c d") == (2 / 3, 2, 3)
    assert word_error_rate("", "") == (0.0, 0, 0)
    assert best_wer(["আমার order টা", "আমার অর্ডারটা"], "আমার অর্ডারটা")["wer"] == 0.0


class _FixedSTT:
    """Returns the same transcript for every audio sample."""

    def __init__(self, transcript: str) -> None:
        self.transcript = transcript
        self.phrase_hints: list[Sequence[str]] = []

    async def stream_transcripts(
        self,
        audio_chunks: AsyncIterator[bytes],
        *,
        language: str = "bn",
        phrase_hints: Sequence[str] = (),
    ) -> AsyncIterator[TranscriptChunk]:
        self.phrase_hints.append(phrase_hints)
        async for _chunk in audio_chunks:
            pass
        yield TranscriptChunk(text=self.transcript, is_final=True, language=language)


class _FailingSTT:
    """Raises a provider error for every audio sample."""

    async def stream_transcripts(
        self,
        audio_chunks: AsyncIterator[bytes],
        *,
        language: str = "bn",
        phrase_hints: Sequence[str] = (),
    ) -> AsyncIterator[TranscriptChunk]:
        _ = language, phrase_hints
        async for _chunk in audio_chunks:
            pass
        raise ProviderTimeoutError("test-stt", "too slow")
        yield TranscriptChunk(text="", is_final=True)


STT_ITEMS: list[dict[str, Any]] = [
    {
        "id": "bn-ec-1",
        "language": "bn",
        "domain_terms": ["ডেলিভারি"],
        "stt_references": [
            "ঢাকার ভিতরে ডেলিভারি চার্জ ৬০ টাকা।",
            "ঢাকার ভিতরে ডেলিভারি চার্জ 60 টাকা",
        ],
    },
    {
        "id": "bn-bk-1",
        "language": "bn",
        "domain_terms": ["কার্ড"],
        "stt_references": ["আমার কার্ড হারিয়ে গেছে।"],
    },
]


async def test_stt_scores_all_speakers_and_reports_missing_audio(tmp_path: Path) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    (audio_dir / "bn-ec-1-speaker1.wav").write_bytes(b"one")
    (audio_dir / "bn-ec-1-speaker2.wav").write_bytes(b"two")
    (audio_dir / "someone-else.wav").write_bytes(b"ignored")

    stt = _FixedSTT("ঢাকার ভিতরে ডেলিভারি চার্জ 70 টাকা")
    report = await run_stt(stt, STT_ITEMS, audio_dir=audio_dir)

    summary = report["summary"]
    assert (summary["samples"], summary["items_with_audio"], summary["missing_items"]) == (
        2,
        1,
        1,
    )
    assert summary["wer"] == 0.1667
    assert summary["errors"] == 0
    assert summary["latency_ms"]["p50"] is not None
    assert len(stt.phrase_hints) == 2
    assert all(hints == ["ডেলিভারি"] for hints in stt.phrase_hints)


async def test_stt_continues_after_provider_error(tmp_path: Path) -> None:
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    (audio_dir / "bn-ec-1.wav").write_bytes(b"audio")
    report = await run_stt(_FailingSTT(), STT_ITEMS, audio_dir=audio_dir)

    assert report["summary"]["errors"] == 1
    assert report["summary"]["wer"] == 1.0
    assert report["results"][0]["error"] == "test-stt: too slow"


class _MapEmbedder:
    """Maps known texts to fixed vectors."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        self.vectors = vectors

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.vectors[text] for text in texts]


class _FailsOnQuery(_MapEmbedder):
    """Fails when asked to embed one specific query."""

    def __init__(self, vectors: dict[str, list[float]], fail_text: str) -> None:
        super().__init__(vectors)
        self.fail_text = fail_text

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if self.fail_text in texts:
            raise ProviderTimeoutError("test-embedder", "too slow")
        return await super().embed(texts)


async def test_retrieval_reports_top1_and_top3_accuracy() -> None:
    passages = [
        {"id": "p-ec-1", "vertical": "ecommerce", "text": "one"},
        {"id": "p-ec-2", "vertical": "ecommerce", "text": "two"},
        {"id": "p-ec-3", "vertical": "ecommerce", "text": "three"},
        {"id": "p-ec-4", "vertical": "ecommerce", "text": "four"},
        {"id": "p-bk-1", "vertical": "bank", "text": "bank"},
    ]
    items: list[dict[str, Any]] = [
        {"id": "en-ec-1", "vertical": "ecommerce", "utterance": "q1", "passage_id": "p-ec-1"},
        {"id": "en-ec-2", "vertical": "ecommerce", "utterance": "q2", "passage_id": "p-ec-2"},
        {"id": "en-ec-3", "vertical": "ecommerce", "utterance": "q3", "passage_id": None},
    ]
    embedder = _MapEmbedder(
        {
            "one": [1.0, 0.0, 0.0],
            "two": [0.0, 1.0, 0.0],
            "three": [0.0, 0.0, 1.0],
            "four": [0.0, 0.0, 0.0],
            "bank": [0.0, 0.0, 1.0],
            "q1": [1.0, 0.0, 0.0],
            "q2": [0.0, 0.0, 1.0],
            "q3": [0.0, 1.0, 0.0],
        }
    )
    report = await run_retrieval(embedder, items, passages)

    summary = report["summary"]
    assert (summary["items"], summary["answerable"], summary["errors"]) == (3, 2, 0)
    assert summary["top1_accuracy"] == 0.5
    assert summary["top3_accuracy"] == 1.0
    assert summary["query_ms"]["p50"] is not None
    rows = report["results"]
    assert rows[0]["rank"] == 1
    assert rows[1]["rank"] == 3
    assert rows[2]["rank"] is None


async def test_retrieval_counts_failed_questions_as_misses() -> None:
    embedder = _FailsOnQuery(
        {
            "Delivery is 60 taka.": [1.0, 0.0],
            "The card fee is 500 taka.": [0.0, 1.0],
            "Delivery charge?": [1.0, 0.0],
        },
        fail_text="Card fee?",
    )
    report = await run_retrieval(embedder, ITEMS, PASSAGES)

    summary = report["summary"]
    assert (summary["answerable"], summary["errors"]) == (2, 1)
    assert summary["top1_accuracy"] == 0.5
    assert summary["top3_accuracy"] == 0.5
    assert report["results"][1]["error"] == "test-embedder: too slow"


class _ChunkTTS:
    """Yields two audio chunks and records the synthesized text."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(
        self,
        text_chunks: AsyncIterator[str],
        *,
        voice: str = "bn-BD-default",
    ) -> AsyncIterator[AudioChunk]:
        _ = voice

        async def _generate() -> AsyncIterator[AudioChunk]:
            async for text in text_chunks:
                self.texts.append(text)
                yield AudioChunk(data=b"\x01\x02\x03\x04", sample_rate=8000, is_final=False)
                yield AudioChunk(data=b"", sample_rate=8000, is_final=True)

        return _generate()


async def test_tts_saves_audio_samples_and_timing(tmp_path: Path) -> None:
    tts = _ChunkTTS()
    report = await run_tts(tts, ITEMS[:1], audio_dir=tmp_path)

    summary = report["summary"]
    assert (summary["samples"], summary["errors"]) == (1, 0)
    assert summary["first_audio_ms"]["p50"] is not None
    assert summary["total_ms"]["p95"] is not None
    row = report["results"][0]
    assert row["audio"] == "en-ec-1.wav"
    assert row["sample_rate"] == 8000
    with wave.open(str(tmp_path / "en-ec-1.wav"), "rb") as wav_file:
        assert (
            wav_file.getnchannels(),
            wav_file.getsampwidth(),
            wav_file.getframerate(),
        ) == (1, 2, 8000)
        assert wav_file.readframes(wav_file.getnframes()) == b"\x01\x02\x03\x04"
    assert tts.texts == ["Delivery charge?"]


def test_command_saves_reports_for_all_layers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, rows in (("dataset", ITEMS), ("passages", PASSAGES)):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["run.py", "--data", str(tmp_path), "--out", str(out)])
    main()

    reports = {
        report["layer"]: report
        for path in out.glob("*.json")
        for report in [json.loads(path.read_text(encoding="utf-8"))]
    }
    assert set(reports) == {"llm", "retrieval", "stt", "tts"}
    llm = reports["llm"]
    assert (llm["provider"], llm["is_fake"], llm["repeat"]) == ("FakeLLM", True, 3)
    assert len(llm["dataset_sha256"]) == 64
    assert reports["retrieval"]["provider"] == "FakeEmbedder"
    assert reports["stt"]["summary"]["missing_items"] == 2
    assert reports["tts"]["summary"]["samples"] == 2
    assert len(list(out.glob("*-tts-FakeTTS-audio/*.wav"))) == 2
    output = capsys.readouterr().out
    assert "FAKE provider" in output
    assert "No audio files found" in output


def test_command_can_run_one_layer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, rows in (("dataset", ITEMS), ("passages", PASSAGES)):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "out"
    monkeypatch.setattr(
        sys,
        "argv",
        ["run.py", "--data", str(tmp_path), "--out", str(out), "--layer", "llm", "--repeat", "1"],
    )
    main()

    [path] = out.glob("*.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["layer"] == "llm"
    assert report["repeat"] == 1
    assert "No audio files found" not in capsys.readouterr().out
