"""Tests for the benchmark runner with fake providers (F11-2)."""

import json
import sys
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from run import main, percentile, run_llm

from app.providers import ChatMessage, FakeLLM, ProviderTimeoutError, TokenChunk

ITEMS: list[dict[str, Any]] = [
    {"id": "en-ec-1", "vertical": "ecommerce", "utterance": "Delivery charge?"},
    {"id": "en-bk-1", "vertical": "bank", "utterance": "Card fee?"},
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


def test_command_saves_a_report_marked_as_fake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, rows in (("dataset", ITEMS), ("passages", PASSAGES)):
        (tmp_path / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["run.py", "--data", str(tmp_path), "--out", str(out)])
    main()

    [saved] = out.glob("*.json")
    report = json.loads(saved.read_text(encoding="utf-8"))
    assert (report["provider"], report["is_fake"], report["repeat"]) == ("FakeLLM", True, 3)
    assert len(report["dataset_sha256"]) == 64
    assert "FAKE provider" in capsys.readouterr().out
