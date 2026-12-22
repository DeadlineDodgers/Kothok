"""Run benchmark questions through candidate providers and save reports (F11-2, FR-11.02)."""

import argparse
import asyncio
import hashlib
import json
import math
import re
import time
import unicodedata
import uuid
import wave
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.modules.answer_engine.prompts.grounded import build_grounded_messages
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers import (
    LLM,
    STT,
    TTS,
    ChatMessage,
    Embedder,
    ProviderBundle,
    ProviderError,
    get_providers,
)

HERE = Path(__file__).parent
AUDIO_EXTENSIONS = (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".webm", ".pcm")
AUDIO_CHUNK_BYTES = 65536
BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
TTS_CHANNELS = 1
TTS_SAMPLE_WIDTH = 2


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read one JSON object per line, skipping empty lines."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def percentile(values: Sequence[float], percent: int) -> float | None:
    """Nearest-rank percentile, or None when there are no values."""
    if not values:
        return None
    return sorted(values)[math.ceil(len(values) * percent / 100) - 1]


def _latency_summary(values: Sequence[float]) -> dict[str, float | None]:
    return {"p50": percentile(values, 50), "p95": percentile(values, 95)}


def _as_chunk(passage: dict[str, Any]) -> RetrievedChunk:
    return RetrievedChunk(
        id=uuid.uuid5(uuid.NAMESPACE_URL, passage["id"]),
        source_id=uuid.uuid5(uuid.NAMESPACE_URL, passage["id"]),
        source_page_id=None,
        content=passage["text"],
        heading_path=None,
        vec_rank=None,
        trgm_rank=None,
        rrf_score=0.0,
    )


async def _ask(llm: LLM, messages: Sequence[ChatMessage]) -> dict[str, Any]:
    """Ask once; a provider error becomes a result, so the run can go on."""
    start = time.perf_counter()
    first_token_ms: float | None = None
    parts: list[str] = []
    try:
        async for chunk in llm.stream(messages):
            if first_token_ms is None and chunk.text:
                first_token_ms = round((time.perf_counter() - start) * 1000, 2)
            parts.append(chunk.text)
    except ProviderError as exc:
        return {"answer": "".join(parts), "error": str(exc)}
    if first_token_ms is None:
        return {"answer": "", "error": "empty answer"}
    total_ms = round((time.perf_counter() - start) * 1000, 2)
    return {
        "answer": "".join(parts),
        "error": None,
        "first_token_ms": first_token_ms,
        "total_ms": total_ms,
    }


async def run_llm(
    llm: LLM,
    items: Sequence[dict[str, Any]],
    passages: Sequence[dict[str, Any]],
    *,
    repeat: int,
) -> dict[str, Any]:
    """Ask every question `repeat` times, using the real prompt and the texts of its vertical."""
    results: list[dict[str, Any]] = []
    for item in items:
        chunks = [_as_chunk(p) for p in passages if p["vertical"] == item["vertical"]]
        messages = build_grounded_messages(item["utterance"], chunks)
        results.append({**item, "runs": [await _ask(llm, messages) for _ in range(repeat)]})

    runs = [run for result in results for run in result["runs"]]
    good = [run for run in runs if run["error"] is None]
    summary: dict[str, Any] = {"runs": len(runs), "errors": len(runs) - len(good)}
    for key in ("first_token_ms", "total_ms"):
        summary[key] = _latency_summary([run[key] for run in good])
    return {"summary": summary, "results": results}


def normalize_text(text: str) -> str:
    """Normalise text for WER: NFC, lowercase, ASCII digits, punctuation as spaces."""
    normalized = unicodedata.normalize("NFC", text).casefold().translate(BANGLA_DIGITS)
    normalized = re.sub(r"(?<=\d),(?=\d)", "", normalized)
    normalized = re.sub(r"['\u2019]", "", normalized)
    spaced = "".join(
        ch if ch.isspace() or ch.isalnum() or unicodedata.category(ch).startswith("M") else " "
        for ch in normalized
    )
    return " ".join(spaced.split())


def _edit_distance(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for row, ref_word in enumerate(reference, 1):
        current = [row]
        for col, hyp_word in enumerate(hypothesis, 1):
            current.append(
                min(
                    previous[col] + 1,
                    current[col - 1] + 1,
                    previous[col - 1] + (ref_word != hyp_word),
                )
            )
        previous = current
    return previous[-1]


def word_error_rate(reference: str, hypothesis: str) -> tuple[float, int, int]:
    """Return (WER, word edits, reference word count) after normalising both sides."""
    ref_words = normalize_text(reference).split()
    hyp_words = normalize_text(hypothesis).split()
    if not ref_words:
        return (0.0 if not hyp_words else 1.0), 0, 0
    edits = _edit_distance(ref_words, hyp_words)
    return edits / len(ref_words), edits, len(ref_words)


def best_wer(references: Sequence[str], hypothesis: str) -> dict[str, Any]:
    """Pick the accepted transcript with the lowest WER for a hypothesis."""
    candidates = []
    for reference in references:
        wer, edits, words = word_error_rate(reference, hypothesis)
        candidates.append((wer, edits, words, reference))
    wer, edits, words, reference = min(candidates, key=lambda row: (row[0], row[1]))
    return {
        "wer": round(wer, 4),
        "errors": edits,
        "reference_words": words,
        "reference": reference,
    }


def _find_audio_files(audio_dir: Path, item_id: str) -> list[Path]:
    """Find files named `<item_id>.<ext>` or `<item_id>-<speaker>.<ext>`."""
    if not audio_dir.is_dir():
        return []
    pattern = re.compile(rf"^{re.escape(item_id)}(?:-[^.]+)?\.[A-Za-z0-9]+$")
    return sorted(
        path
        for path in audio_dir.iterdir()
        if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS and pattern.match(path.name)
    )


async def _file_chunks(data: bytes) -> AsyncIterator[bytes]:
    for offset in range(0, len(data), AUDIO_CHUNK_BYTES):
        yield data[offset : offset + AUDIO_CHUNK_BYTES]


async def _transcribe(
    stt: STT,
    data: bytes,
    *,
    language: str,
    phrase_hints: Sequence[str],
) -> dict[str, Any]:
    start = time.perf_counter()
    finals: list[str] = []
    interim: list[str] = []
    try:
        async for chunk in stt.stream_transcripts(
            _file_chunks(data), language=language, phrase_hints=phrase_hints
        ):
            if chunk.is_final:
                finals.append(chunk.text)
            else:
                interim.append(chunk.text)
    except ProviderError as exc:
        return {"transcript": " ".join(finals), "error": str(exc)}
    transcript = " ".join(finals) if finals else " ".join(interim)
    return {
        "transcript": transcript,
        "error": None,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
    }


async def run_stt(
    stt: STT,
    items: Sequence[dict[str, Any]],
    *,
    audio_dir: Path,
) -> dict[str, Any]:
    """Transcribe each recorded question and score it against every accepted transcript."""
    results: list[dict[str, Any]] = []
    missing = 0
    for item in items:
        files = _find_audio_files(audio_dir, item["id"])
        if not files:
            missing += 1
            continue
        language = "en" if item["language"] == "en" else "bn"
        for path in files:
            transcribed = await _transcribe(
                stt,
                path.read_bytes(),
                language=language,
                phrase_hints=item.get("domain_terms", ()),
            )
            row: dict[str, Any] = {
                "item_id": item["id"],
                "audio": path.name,
                "transcript": transcribed["transcript"],
                "error": transcribed["error"],
            }
            if transcribed["error"] is None:
                scored = best_wer(item["stt_references"], transcribed["transcript"])
                row.update(scored)
                row["latency_ms"] = transcribed["latency_ms"]
            else:
                row["reference_words"] = min(
                    (len(normalize_text(ref).split()) for ref in item["stt_references"]),
                    default=0,
                )
            results.append(row)

    good = [row for row in results if row["error"] is None]
    failed_words = sum(row.get("reference_words", 0) for row in results if row["error"] is not None)
    total_errors = sum(row["errors"] for row in good) + failed_words
    total_words = sum(row["reference_words"] for row in good) + failed_words
    summary: dict[str, Any] = {
        "samples": len(results),
        "items_with_audio": len(items) - missing,
        "missing_items": missing,
        "errors": len(results) - len(good),
        "wer": round(total_errors / total_words, 4) if total_words else None,
        "latency_ms": _latency_summary([row["latency_ms"] for row in good]),
    }
    return {"summary": summary, "results": results}


def _cosine(left: Sequence[float], right: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


async def run_retrieval(
    embedder: Embedder,
    items: Sequence[dict[str, Any]],
    passages: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Rank passages by cosine similarity and score whether `passage_id` is top-1 or top-3."""
    passages_by_vertical: dict[str, list[dict[str, Any]]] = {}
    for passage in passages:
        passages_by_vertical.setdefault(passage["vertical"], []).append(passage)

    try:
        start = time.perf_counter()
        passage_vectors = await embedder.embed([p["text"] for p in passages])
        passage_embed_ms = round((time.perf_counter() - start) * 1000, 2)
    except ProviderError as exc:
        answerable_count = sum(1 for item in items if item.get("passage_id"))
        return {
            "summary": {
                "items": len(items),
                "answerable": answerable_count,
                "errors": len(items),
                "top1_accuracy": None,
                "top3_accuracy": None,
                "passage_embed_ms": None,
                "query_ms": _latency_summary([]),
                "error": str(exc),
            },
            "results": [],
        }
    vectors = {p["id"]: vector for p, vector in zip(passages, passage_vectors, strict=True)}
    results: list[dict[str, Any]] = []
    latencies: list[float] = []
    for item in items:
        start = time.perf_counter()
        try:
            query_vectors = await embedder.embed([item["utterance"]])
        except ProviderError as exc:
            results.append(
                {
                    "item_id": item["id"],
                    "passage_id": item.get("passage_id"),
                    "ranked": [],
                    "rank": None,
                    "error": str(exc),
                }
            )
            continue
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        latencies.append(latency_ms)
        query = query_vectors[0]
        candidates = passages_by_vertical.get(item["vertical"], [])
        ranked = sorted(
            candidates,
            key=lambda p: (-_cosine(query, vectors[p["id"]]), p["id"]),
        )
        ranked_ids = [p["id"] for p in ranked]
        expected = item.get("passage_id")
        rank = ranked_ids.index(expected) + 1 if expected in ranked_ids else None
        results.append(
            {
                "item_id": item["id"],
                "passage_id": expected,
                "ranked": ranked_ids[:3],
                "rank": rank,
                "error": None,
                "latency_ms": latency_ms,
            }
        )

    answerable_rows = [row for row in results if row["passage_id"]]
    total = len(answerable_rows)
    summary: dict[str, Any] = {
        "items": len(items),
        "answerable": total,
        "errors": sum(row["error"] is not None for row in answerable_rows),
        "top1_accuracy": (
            round(sum(row["rank"] == 1 for row in answerable_rows) / total, 4) if total else None
        ),
        "top3_accuracy": (
            round(
                sum(row["rank"] is not None and row["rank"] <= 3 for row in answerable_rows)
                / total,
                4,
            )
            if total
            else None
        ),
        "passage_embed_ms": passage_embed_ms,
        "query_ms": _latency_summary(latencies),
    }
    return {"summary": summary, "results": results}


async def _text_chunks(text: str) -> AsyncIterator[str]:
    yield text


async def _synthesize(tts: TTS, text: str) -> dict[str, Any]:
    start = time.perf_counter()
    first_audio_ms: float | None = None
    parts: list[bytes] = []
    sample_rate = 16000
    try:
        async for chunk in tts.synthesize(_text_chunks(text)):
            if chunk.data and first_audio_ms is None:
                first_audio_ms = round((time.perf_counter() - start) * 1000, 2)
            sample_rate = chunk.sample_rate
            parts.append(chunk.data)
    except ProviderError as exc:
        return {"audio": b"".join(parts), "error": str(exc)}
    if first_audio_ms is None:
        return {"audio": b"", "error": "empty audio"}
    return {
        "audio": b"".join(parts),
        "error": None,
        "sample_rate": sample_rate,
        "first_audio_ms": first_audio_ms,
        "total_ms": round((time.perf_counter() - start) * 1000, 2),
    }


def _write_wav(path: Path, data: bytes, *, sample_rate: int) -> None:
    """Write mono 16-bit PCM samples as a WAV file."""
    frame_bytes = TTS_CHANNELS * TTS_SAMPLE_WIDTH
    padding = (-len(data)) % frame_bytes
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(TTS_CHANNELS)
        wav_file.setsampwidth(TTS_SAMPLE_WIDTH)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(data + b"\x00" * padding)


async def run_tts(
    tts: TTS,
    items: Sequence[dict[str, Any]],
    *,
    audio_dir: Path | None = None,
) -> dict[str, Any]:
    """Synthesize every question so people can score naturalness and pronunciation."""
    if audio_dir is not None:
        await asyncio.to_thread(audio_dir.mkdir, parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    for item in items:
        synthesized = await _synthesize(tts, item["utterance"])
        row: dict[str, Any] = {
            "item_id": item["id"],
            "audio": None,
            "error": synthesized["error"],
        }
        if synthesized["error"] is None:
            filename = f"{item['id']}.wav"
            row.update(
                {
                    "audio": filename,
                    "sample_rate": synthesized["sample_rate"],
                    "first_audio_ms": synthesized["first_audio_ms"],
                    "total_ms": synthesized["total_ms"],
                }
            )
            if audio_dir is not None:
                target = audio_dir / filename
                await asyncio.to_thread(
                    _write_wav,
                    target,
                    synthesized["audio"],
                    sample_rate=synthesized["sample_rate"],
                )
        results.append(row)

    good = [row for row in results if row["error"] is None]
    summary: dict[str, Any] = {
        "samples": len(results),
        "errors": len(results) - len(good),
        "first_audio_ms": _latency_summary([row["first_audio_ms"] for row in good]),
        "total_ms": _latency_summary([row["total_ms"] for row in good]),
    }
    return {"summary": summary, "results": results}


def _report_base(
    *,
    layer: str,
    provider: str,
    started: datetime,
    dataset_sha256: str,
) -> dict[str, Any]:
    return {
        "layer": layer,
        "provider": provider,
        "is_fake": provider.startswith("Fake"),
        "started_at": started.isoformat(),
        "dataset_sha256": dataset_sha256,
    }


async def run_layers(
    providers: ProviderBundle,
    layers: Sequence[str],
    items: Sequence[dict[str, Any]],
    passages: Sequence[dict[str, Any]],
    *,
    repeat: int,
    data_dir: Path,
    out_dir: Path,
    started: datetime,
    timestamp: str,
    dataset_sha256: str,
) -> None:
    """Run all selected layers in one event loop and save each report."""
    for layer in layers:
        if layer == "llm":
            provider = type(providers.llm).__name__
            body: dict[str, Any] = {
                "repeat": repeat,
                **await run_llm(providers.llm, items, passages, repeat=repeat),
            }
        elif layer == "retrieval":
            provider = type(providers.embedder).__name__
            body = await run_retrieval(providers.embedder, items, passages)
        elif layer == "stt":
            provider = type(providers.stt).__name__
            body = await run_stt(providers.stt, items, audio_dir=data_dir / "audio")
            if body["summary"]["items_with_audio"] == 0:
                print(f"No audio files found in {data_dir / 'audio'}; record audio first.")
        else:
            provider = type(providers.tts).__name__
            tts_dir = out_dir / f"{timestamp}-tts-{provider}-audio"
            body = await run_tts(providers.tts, items, audio_dir=tts_dir)
            body["audio_dir"] = str(tts_dir)

        report = _report_base(
            layer=layer,
            provider=provider,
            started=started,
            dataset_sha256=dataset_sha256,
        )
        report.update(body)
        path = out_dir / f"{timestamp}-{layer}-{provider}.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if report["is_fake"]:
            print("FAKE provider: these numbers say nothing about a real model.")
        print(json.dumps(report["summary"], indent=2))
        print(f"Saved to {path}")


def main() -> None:
    """Run the selected benchmark layers, save full reports, and print each summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, choices=range(1, 21), default=3, metavar="1-20")
    parser.add_argument("--data", type=Path, default=HERE)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "raw")
    parser.add_argument(
        "--layer",
        choices=("llm", "retrieval", "stt", "tts", "all"),
        default="all",
    )
    args = parser.parse_args()

    dataset = args.data / "dataset.jsonl"
    dataset_sha256 = hashlib.sha256(dataset.read_bytes()).hexdigest()
    items = load_jsonl(dataset)
    passages = load_jsonl(args.data / "passages.jsonl")
    providers = get_providers()
    started = datetime.now(UTC)
    timestamp = f"{started:%Y%m%dT%H%M%SZ}"
    layers = ("llm", "retrieval", "stt", "tts") if args.layer == "all" else (args.layer,)
    args.out.mkdir(parents=True, exist_ok=True)

    asyncio.run(
        run_layers(
            providers,
            layers,
            items,
            passages,
            repeat=args.repeat,
            data_dir=args.data,
            out_dir=args.out,
            started=started,
            timestamp=timestamp,
            dataset_sha256=dataset_sha256,
        )
    )


if __name__ == "__main__":
    main()
