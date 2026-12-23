"""Checks that every benchmark line is complete, valid, and consistent (F11-1, FR-11.01)."""

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
VERTICALS = {"ec": "ecommerce", "bk": "bank", "is": "islamic"}
LANGUAGES = {"bn": "bn", "en": "en", "mix": "mixed"}
BEHAVIOURS = {"answer", "not_sure", "handoff", "refuse"}
FIELDS = {
    "id",
    "vertical",
    "language",
    "utterance",
    "expected_intent",
    "domain_terms",
    "expected_behaviour",
    "passage_id",
    "expected_answer",
    "stt_references",
}
BANGLA = re.compile(r"[\u0980-\u09ff]")
LATIN = re.compile(r"[A-Za-z]")


def _load(name: str) -> list[dict[str, Any]]:
    text = (HERE / name).read_text(encoding="utf-8")
    assert text == unicodedata.normalize("NFC", text), f"{name} must be NFC text (NFR-L-02)"
    return [json.loads(line) for line in text.splitlines()]


ITEMS = _load("dataset.jsonl")
PASSAGES = {p["id"]: p for p in _load("passages.jsonl")}


def test_ids_are_unique_and_match_the_language_and_vertical() -> None:
    assert len({item["id"] for item in ITEMS}) == len(ITEMS)
    assert len(PASSAGES) == len(_load("passages.jsonl"))
    for item in ITEMS:
        match = re.fullmatch(r"(bn|en|mix)-(ec|bk|is)-\d+", item["id"])
        assert match, item["id"]
        assert item["language"] == LANGUAGES[match[1]], item["id"]
        assert item["vertical"] == VERTICALS[match[2]], item["id"]


def test_every_line_has_valid_fields() -> None:
    for item in ITEMS:
        assert set(item) == FIELDS, item["id"]
        assert item["expected_behaviour"] in BEHAVIOURS, item["id"]
        assert item["domain_terms"], item["id"]
        assert all(term in item["utterance"] for term in item["domain_terms"]), item["id"]
        assert item["stt_references"][0] == item["utterance"], item["id"]


def test_expected_behaviour_agrees_with_the_passage() -> None:
    for item in ITEMS:
        passage_id = item["passage_id"]
        if passage_id is not None:
            assert PASSAGES[passage_id]["vertical"] == item["vertical"], item["id"]
        if item["expected_behaviour"] == "answer":
            assert passage_id and item["expected_answer"], item["id"]
        else:
            assert item["expected_answer"] is None, item["id"]
        if item["expected_behaviour"] == "not_sure":
            assert passage_id is None, item["id"]


def test_every_group_has_lines_and_an_answerable_question() -> None:
    sizes = Counter((item["vertical"], item["language"]) for item in ITEMS)
    answerable = {
        (item["vertical"], item["language"])
        for item in ITEMS
        if item["expected_behaviour"] == "answer"
    }
    assert len(sizes) == 9
    assert min(sizes.values()) >= 10
    assert answerable == set(sizes)


def test_banglish_covers_both_scripts_and_has_more_than_one_transcript() -> None:
    for vertical in VERTICALS.values():
        lines = [i for i in ITEMS if i["vertical"] == vertical and i["language"] == "mixed"]
        assert {bool(BANGLA.search(i["utterance"])) for i in lines} == {True, False}
        assert all(len(i["stt_references"]) >= 2 for i in lines)
        assert all(
            any(BANGLA.search(ref) and not LATIN.search(ref) for ref in i["stt_references"])
            for i in lines
        )
