"""Run the benchmark questions through the LLM and save answers and times (F11-2, FR-11.02)."""

import argparse
import asyncio
import hashlib
import json
import math
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.modules.answer_engine.prompts.grounded import build_grounded_messages
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers import LLM, ChatMessage, ProviderError, get_providers

HERE = Path(__file__).parent


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read one JSON object per line, skipping empty lines."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def percentile(values: Sequence[float], percent: int) -> float | None:
    """Nearest-rank percentile, or None when there are no values."""
    if not values:
        return None
    return sorted(values)[math.ceil(len(values) * percent / 100) - 1]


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
        values = [run[key] for run in good]
        summary[key] = {"p50": percentile(values, 50), "p95": percentile(values, 95)}
    return {"summary": summary, "results": results}


def main() -> None:
    """Run the benchmark, save the full report, and print the summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, choices=range(1, 21), default=3, metavar="1-20")
    parser.add_argument("--data", type=Path, default=HERE)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "raw")
    args = parser.parse_args()

    dataset = args.data / "dataset.jsonl"
    llm = get_providers().llm
    provider = type(llm).__name__
    started = datetime.now(UTC)
    report = {
        "layer": "llm",
        "provider": provider,
        "is_fake": provider.startswith("Fake"),
        "started_at": started.isoformat(),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "repeat": args.repeat,
        **asyncio.run(
            run_llm(
                llm,
                load_jsonl(dataset),
                load_jsonl(args.data / "passages.jsonl"),
                repeat=args.repeat,
            )
        ),
    }

    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{started:%Y%m%dT%H%M%SZ}-llm-{provider}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if report["is_fake"]:
        print("FAKE provider: these numbers say nothing about a real model.")
    print(json.dumps(report["summary"], indent=2))
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()
