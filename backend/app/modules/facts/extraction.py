"""Find facts in one text part, and check each one against the text (F3-2, design §6.2)."""

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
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


def numbers_in(text: str) -> set[str]:
    """Return the numbers in a text; `১,২০০`, `1,200`, and `1200.00` are the same number."""
    ascii_digits = "".join(str(unicodedata.decimal(ch, ch)) for ch in text)
    numbers = set()
    for match in _NUMBER_RE.findall(ascii_digits):
        number = match.replace(",", "")
        numbers.add(number.rstrip("0").rstrip(".") if "." in number else number)
    return numbers


def build_fact_key(kind: FactKind, name: str) -> str:
    """Build a stable key, for example `price.honey_500_g`, for a fact no pack expects."""
    folded = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", name).casefold())
    # Keep marks (M), because Bangla vowel signs are marks.
    kept = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in folded)
    key = f"{kind}.{'_'.join(kept.split()) or 'unnamed'}"
    if len(key) <= MAX_KEY_CHARS:
        return key
    digest = hashlib.sha256(key.encode()).hexdigest()[:8]
    return f"{key[: MAX_KEY_CHARS - 9]}_{digest}"


def _one_line(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _supporting_text(text: str, quote: str, value_numbers: set[str]) -> str | None:
    """Return the whole sentences around the quote, or None if they do not support the value."""
    sentences = [
        _one_line(sentence) for line in text.splitlines() for sentence in split_sentences(line)
    ]
    joined = " ".join(sentences)
    wanted = _one_line(quote)
    start = joined.find(wanted)
    while start != -1:
        end = start + len(wanted)
        touched, position = [], 0
        for sentence in sentences:
            if position < end and position + len(sentence) > start:
                touched.append(sentence)
            position += len(sentence) + 1
        # Whole sentences, so a quote cut from "160 BDT" to "60 BDT" cannot pass.
        found = " ".join(touched)
        if len(touched) <= MAX_QUOTE_SENTENCES and value_numbers <= numbers_in(found):
            return found
        start = joined.find(wanted, start + 1)
    return None


def _check(candidate: _Candidate, pack: VerticalPack, text: str) -> FoundFact | None:
    """Turn one candidate into a fact, or return None if the text does not support it."""
    value_numbers = numbers_in(candidate.value)
    snippet = _supporting_text(text, candidate.quote, value_numbers)
    if snippet is None:
        return None
    # "Sixty taka" has no digits to compare, so the words themselves must be in the text.
    if (
        candidate.kind in _AMOUNT_KINDS
        and not value_numbers
        and _one_line(candidate.value).casefold() not in snippet.casefold()
    ):
        return None

    value_bn = candidate.value_bn
    if value_bn is not None and numbers_in(value_bn) != value_numbers:
        value_bn = None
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


def check_answer(answer: str, pack: VerticalPack, text: str) -> list[FoundFact]:
    """Read the model's JSON and keep only the facts that the text supports."""
    # Models often put the JSON inside a ```json block.
    payload = answer[answer.find("{") : answer.rfind("}") + 1]
    try:
        items = _Answer.model_validate_json(payload).facts
    except ValidationError as exc:
        raise BrokenAnswerError("The model did not return the expected JSON") from exc

    found: dict[tuple[str, str], FoundFact] = {}
    for item in items:
        try:
            fact = _check(_Candidate.model_validate(item), pack, text)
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


async def find_facts(llm: LLM, pack: VerticalPack, text: str) -> list[FoundFact]:
    """Ask the model for the facts in one text part; broken JSON gets one more try."""
    try:
        return check_answer(await _ask(llm, pack, text), pack, text)
    except BrokenAnswerError:
        _logger.warning("facts_answer_broken")
    return check_answer(await _ask(llm, pack, text), pack, text)
