"""Benchmark runner for Bangla, English, and Banglish evaluation (F11-2, FR-11.02)."""

import asyncio
import json
import time
from pathlib import Path

from app.providers import ChatMessage, get_providers


async def run_benchmark(dataset_path: Path) -> list[dict[str, object]]:
    """Run each benchmark utterance through the configured providers and record latency."""
    providers = get_providers()
    results: list[dict[str, object]] = []

    for line in dataset_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        start = time.perf_counter()
        chunks = [
            chunk.text
            async for chunk in providers.llm.stream(
                [ChatMessage(role="user", content=item["utterance"])]
            )
        ]
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        results.append(
            {
                "id": item["id"],
                "vertical": item["vertical"],
                "language": item["language"],
                "latency_ms": elapsed_ms,
                "output_preview": "".join(chunks)[:120],
            }
        )
    return results


def main() -> None:
    """CLI entrypoint for running the benchmark."""
    dataset = Path(__file__).parent / "dataset.jsonl"
    results = asyncio.run(run_benchmark(dataset))
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
