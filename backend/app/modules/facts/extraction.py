"""Find facts in one text part, and check each one against the text (F3-2, design §6.2)."""

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    ValidatorFunctionWrapHandler,
    WrapValidator,
)

from app.core.logging import get_logger
from app.modules.facts.schemas import FactValue
from app.modules.sources.chunker import split_sentences
from app.modules.sources.schemas import NoteText, ShortText, Term
from app.providers.base import LLM
from app.verticals import FactKind, VerticalPack
from app.verticals.extraction_prompt import build_extraction_messages

_logger = get_logger(__name__)

MAX_ANSWER_TOKENS = 4096
ANSWER_TIMEOUT_SECONDS = 60.0
MAX_QUOTE_SENTENCES = 3
"""A longer quote would make the number check meaningless."""

MAX_KEY_CHARS = 120
_AMOUNT_KINDS = ("price", "charge")
# A table or CSV row ("Price: 450, Stock: 3") or a labelled line.
_ROW_RE = re.compile(r"[^:,।.?!]{1,60}:\s")
_LIST_ITEM_RE = re.compile(r"(?:[-*+•]|[0-9০-৯]+[.)])\s")
_FACTS_START_RE = re.compile(r'"facts"\s*:\s*\[')
# 1,200 and 1,20,000 are one number; 10, 20 are two.
_NUMBER_RE = re.compile(r"\d{1,3}(?:,\d{2,3})*,\d{3}(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?")


class BrokenAnswerError(Exception):
    """The model did not return the JSON we asked for, even after a second try."""


def _none_if_invalid(value: Any, handler: ValidatorFunctionWrapHandler) -> Any:
    try:
        return handler(value)
    except ValidationError:
        return None


_Lenient = WrapValidator(_none_if_invalid)
"""A bad optional field is left out, so it does not cost us the whole fact."""


class _Candidate(BaseModel):
    """One fact as the model wrote it; nothing here is trusted yet."""

    kind: FactKind
    name: ShortText
    value: FactValue
    quote: NoteText
    key: Annotated[str | None, _Lenient] = None
    name_bn: Annotated[ShortText | None, _Lenient] = None
    value_bn: Annotated[FactValue | None, _Lenient] = None
    price_bdt: Annotated[Annotated[int, Field(ge=0, le=2_000_000_000)] | None, _Lenient] = None
    category: Annotated[Term | None, _Lenient] = None
    keywords: Annotated[list[Term] | None, _Lenient] = None


class _Answer(BaseModel):
    facts: list[Any]


@dataclass(frozen=True, slots=True)
class FoundFact:
    """One fact that passed every check, ready to be saved as `pending`."""

    kind: FactKind
    fact_key: str
    name: str
    value: str
    snippet: str
    name_bn: str | None = None
    value_bn: str | None = None
    price_bdt: int | None = None
    category: str | None = None
    keywords: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PartResult:
    """The facts of one text part; not complete if the model's answer was cut off."""

    facts: list[FoundFact]
    complete: bool


def _ascii_digits(text: str) -> str:
    return "".join(str(unicodedata.decimal(ch, ch)) for ch in text)


def _words(text: str) -> list[str]:
    """Split a text into lower-case words, with `৫০০` and `500` as the same word."""
    folded = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", text).casefold())
    # Keep marks (M), because Bangla vowel signs are marks.
    kept = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in folded)
    return _ascii_digits(kept).split()


def _has_words(text: str, wanted: str) -> bool:
    words = " ".join(_words(wanted))
    return bool(words) and f" {words} " in f" {' '.join(_words(text))} "


def numbers_in(text: str) -> set[str]:
    """Return the numbers in a text; `১,২০০`, `1,200`, and `1200.00` are the same number."""
    numbers = set()
    for match in _NUMBER_RE.findall(_ascii_digits(text)):
        number = match.replace(",", "")
        numbers.add(number.rstrip("0").rstrip(".") if "." in number else number)
    return numbers


def build_fact_key(kind: FactKind, name: str) -> str:
    """Build a stable key, for example `price.honey_500_g`, for a fact no pack expects."""
    key = f"{kind}.{'_'.join(_words(name)) or 'unnamed'}"
    if len(key) <= MAX_KEY_CHARS:
        return key
    digest = hashlib.sha256(key.encode()).hexdigest()[:8]
    return f"{key[: MAX_KEY_CHARS - 9]}_{digest}"


def _one_line(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _has_sentence_end(line: str) -> bool:
    return len(split_sentences(f"{line} x")) > 1


def _starts_new_item(line: str, following: str) -> bool:
    """True if `following` is a list item or a row, so it never continues `line`."""
    if _LIST_ITEM_RE.match(following):
        return True
    # "for these areas: Dhaka" continues a sentence, unless the line before is a row too.
    return bool(_ROW_RE.match(following)) and (
        not following[0].islower() or bool(_ROW_RE.match(line))
    )


def _is_wrapped(lines: list[str], index: int) -> bool:
    """True if the line after `index` continues the same sentence, as in text from a PDF."""
    line, rest = lines[index], []
    if len(split_sentences(f"{line} x")) > len(split_sentences(line)):
        return False
    for before, following in pairwise(lines[index:]):
        if _starts_new_item(before, following):
            break
        rest.append(following)
    if not rest:
        return False
    # Product rows have no full stop at the end, so they stay apart.
    return (
        rest[0][0].islower()
        or line[-1] in ",;(-–/"
        or (line[-1] == "." and rest[0][0].isdigit())
        or any(_has_sentence_end(following) for following in rest)
    )


def _whole_sentences(lines: list[str], heading_path: str | None) -> list[str]:
    """Split lines into sentences, after joining the ones that were wrapped."""
    headings = {_one_line(title).casefold() for title in (heading_path or "").split(" > ")}
    first = 0
    while first < len(lines) and lines[first].casefold() in headings:
        first += 1
    blocks, body = lines[:first], lines[first:]
    current = ""
    for index, line in enumerate(body):
        current = f"{current} {line}".strip()
        if not _is_wrapped(body, index):
            blocks.append(current)
            current = ""
    return [sentence for block in blocks for sentence in split_sentences(block)]


def _touched(pieces: list[str], start: int, end: int) -> list[str]:
    """Return the pieces that overlap start..end of the pieces joined with spaces."""
    touched, position = [], 0
    for piece in pieces:
        if position < end and position + len(piece) > start:
            touched.append(piece)
        position += len(piece) + 1
    return touched


def _supporting_text(
    text: str, quote: str, value_numbers: set[str], heading_path: str | None
) -> tuple[str, str] | None:
    """Return the quoted lines and their whole sentences, or None if the text has no support."""
    lines = [line for raw in text.splitlines() if (line := _one_line(raw))]
    line_parts = [part for line in lines for part in split_sentences(line)]
    sentences = _whole_sentences(lines, heading_path)
    joined = " ".join(lines)
    wanted = _one_line(quote)
    start = joined.find(wanted)
    while start != -1:
        end = start + len(wanted)
        # Numbers are checked on the quoted lines only; the reviewer sees the whole sentence.
        # Never the bare quote: it could cut "160 BDT" to "60 BDT".
        quoted = " ".join(_touched(line_parts, start, end))
        whole = _touched(sentences, start, end)
        if len(whole) <= MAX_QUOTE_SENTENCES and value_numbers <= numbers_in(quoted):
            return quoted, " ".join(whole)
        start = joined.find(wanted, start + 1)
    return None


def _check(
    candidate: _Candidate, pack: VerticalPack, text: str, heading_path: str | None
) -> FoundFact | None:
    """Turn one candidate into a fact, or return None if the text does not support it."""
    value_numbers = numbers_in(candidate.value)
    support = _supporting_text(text, candidate.quote, value_numbers, heading_path)
    if support is None:
        return None
    quoted, snippet = support

    value_bn = candidate.value_bn
    if value_bn is not None and numbers_in(value_bn) != value_numbers:
        value_bn = None
    # "Free" has no digits to compare, so the word itself must be in the text.
    if (
        candidate.kind in _AMOUNT_KINDS
        and not value_numbers
        and not _has_words(quoted, candidate.value)
        and not (value_bn and _has_words(quoted, value_bn))
    ):
        return None

    price = candidate.price_bdt
    if price is not None and str(price) not in value_numbers:
        price = None

    expected = next(
        (
            fact
            for fact in pack.expected_facts
            if fact.key == candidate.key and fact.kind == candidate.kind
        ),
        None,
    )
    if expected is None and not numbers_in(candidate.name) <= numbers_in(text):
        return None
    name_bn = candidate.name_bn
    if name_bn is not None and numbers_in(name_bn) != numbers_in(candidate.name):
        name_bn = None
    return FoundFact(
        kind=candidate.kind,
        fact_key=expected.key if expected else build_fact_key(candidate.kind, candidate.name),
        name=expected.name if expected else candidate.name,
        name_bn=expected.name_bn if expected else name_bn,
        value=candidate.value,
        value_bn=value_bn,
        price_bdt=price,
        category=candidate.category,
        keywords=(candidate.keywords or [])[:20],
        snippet=snippet,
    )


def _read_items(answer: str) -> list[Any]:
    # Models often put the JSON inside a ```json block.
    payload = answer[answer.find("{") : answer.rfind("}") + 1]
    try:
        return _Answer.model_validate_json(payload).facts
    except ValidationError as exc:
        raise BrokenAnswerError("The model did not return the expected JSON") from exc


def _read_complete_items(answer: str) -> list[Any]:
    """Return the items that were finished before the answer was cut off."""
    start = _FACTS_START_RE.search(answer)
    items: list[Any] = []
    if start is None:
        return items
    decoder, position = json.JSONDecoder(), start.end()
    while True:
        position += len(answer[position:]) - len(answer[position:].lstrip(" \r\n\t,"))
        try:
            item, position = decoder.raw_decode(answer, position)
        except (ValueError, RecursionError):
            return items
        items.append(item)


def _check_items(
    items: list[Any], pack: VerticalPack, text: str, heading_path: str | None
) -> list[FoundFact]:
    """Keep only the facts that the text supports, each one once."""
    found: dict[tuple[str, str], FoundFact] = {}
    for item in items:
        try:
            fact = _check(_Candidate.model_validate(item), pack, text, heading_path)
        except ValidationError:
            continue
        if fact is not None:
            found.setdefault((fact.fact_key, fact.value), fact)
    _logger.info("facts_checked", returned=len(items), kept=len(found))
    return list(found.values())


async def _ask(llm: LLM, pack: VerticalPack, text: str) -> str:
    messages = build_extraction_messages(pack, text)
    stream = llm.stream(messages, max_tokens=MAX_ANSWER_TOKENS, timeout=ANSWER_TIMEOUT_SECONDS)
    return "".join([chunk.text async for chunk in stream])


async def find_facts(
    llm: LLM, pack: VerticalPack, text: str, *, heading_path: str | None = None
) -> PartResult:
    """Ask the model for the facts in one text part; broken JSON gets one more try."""
    finished: list[Any] = []
    for _attempt in range(2):
        answer = await _ask(llm, pack, text)
        try:
            items = _read_items(answer)
        except BrokenAnswerError:
            _logger.warning("facts_answer_broken")
            finished += _read_complete_items(answer)
        else:
            return PartResult(_check_items(items, pack, text, heading_path), complete=True)
    if not finished:
        raise BrokenAnswerError("The model did not return the expected JSON")
    return PartResult(_check_items(finished, pack, text, heading_path), complete=False)
