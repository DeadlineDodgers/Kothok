"""Structured fact-intent lookup and e-commerce product filtering (F4-5, FR-4.03, VR-E-02)."""

from __future__ import annotations

import re
import unicodedata
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

FactKind = Literal["price", "charge", "hours", "branch", "stock", "product"]

_BANGLA_RE = re.compile(r"[\u0980-\u09ff]")
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_THOUSANDS_COMMA_RE = re.compile(r"(?<=\d),(?=\d)")
_RANGE_RE = re.compile(r"(\d+)\s*(?:-|to|থেকে)\s*(\d+)", re.IGNORECASE)
_MAX_PRICE_RE = re.compile(r"(?:under|below|max|<=?)\s*(\d+)|(\d+)\s*(?:টাকার)?\s*(?:নিচে|কম)", re.I)
_MIN_PRICE_RE = re.compile(r"(?:above|over|min|>=?)\s*(\d+)|(\d+)\s*(?:টাকার)?\s*(?:উপরে|বেশি)", re.I)
_PRICE_WORD_RE = re.compile(
    r"(?:\b(?:bdt|tk|taka|price|prices|cost|budget|dam)\b|৳|টাকা|টাকার|দাম)",
    re.IGNORECASE,
)
_NON_PRICE_UNIT_AFTER_RE = re.compile(
    r"^\s*(?:(?:days?|weeks?|months?|years?|hours?|minutes?|mins?|sizes?|inch(?:es)?|cm|mm|kg|gm|g|ml|l|liters?|litres?|pcs?|pieces?|packs?)\b|"
    r"দিন|সপ্তাহ|মাস|বছর|ঘণ্টা|মিনিট|সাইজ|ইঞ্চি|কেজি|গ্রাম|পিস)",
    re.IGNORECASE,
)
_NON_PRICE_CONTEXT_BEFORE_RE = re.compile(
    r"(?:\b(?:size|sizes)\b|সাইজ)\s*(?:is|=|:)?\s*$",
    re.IGNORECASE,
)

_DISPUTE_TERMS: tuple[str, ...] = (
    "damaged",
    "broken",
    "defective",
    "refund",
    "return",
    "missing",
    "wrong item",
    "নষ্ট",
    "ভাঙা",
    "রিফান্ড",
    "ফেরত",
)

_EXCLUSION_TERMS: tuple[str, ...] = (
    "outside",
    "except",
    "excluding",
    "baire",
    "bairer",
    "chara",
    "বাইরে",
    "ছাড়া",
    "ব্যতীত",
)

_GENERIC_PRODUCT_TERMS: tuple[str, ...] = (
    "product",
    "products",
    "item",
    "items",
    "পণ্য",
)

_INTENT_KEYWORDS: tuple[tuple[FactKind, tuple[str, ...]], ...] = (
    ("charge", ("ডেলিভারি চার্জ", "delivery charge", "shipping fee", "delivery fee", "চার্জ")),
    (
        "hours",
        (
            "opening hours",
            "business hours",
            "shop hours",
            "open time",
            "closing time",
            "hours",
            "timing",
            "কখন খোলা",
            "খোলার সময়",
            "বন্ধ কখন",
        ),
    ),
    ("branch", ("শাখা", "branch", "ঠিকানা", "address", "location", "শোরুম")),
    ("stock", ("স্টক", "stock", "available", "আছে কি")),
    ("product", ("category", "ক্যাটাগরি", "product", "products", "পণ্য", "under", "below", "নিচে")),
    ("price", ("দাম", "price", "dam", "cost", "কত টাকা")),
)


@dataclass(frozen=True, slots=True)
class ApprovedFact:
    """One approved structured fact or product entry pinned to a knowledge release."""

    id: str
    workspace_id: uuid.UUID
    kind: FactKind
    name: str
    value: str
    source_id: str
    name_bn: str | None = None
    value_bn: str | None = None
    category: str = ""
    price_bdt: int | None = None
    keywords: tuple[str, ...] = ()
    review_status: Literal["approved", "pending", "rejected"] = "approved"
    release_from: int = 1
    release_to: int | None = None

    def is_eligible(self, workspace_id: uuid.UUID, release_version: int) -> bool:
        return (
            self.workspace_id == workspace_id
            and self.review_status == "approved"
            and self.release_from <= release_version
            and (self.release_to is None or self.release_to > release_version)
        )

    def format_for_question(self, *, is_bangla: bool) -> str | None:
        """Return localized text, or None if a Bangla question only has English text."""
        if is_bangla:
            if self.name_bn and self.value_bn:
                return f"{self.name_bn}: {self.value_bn}"
            if _BANGLA_RE.search(self.name) or _BANGLA_RE.search(self.value):
                return f"{self.name}: {self.value}"
            return None
        return f"{self.name}: {self.value}"


@dataclass(frozen=True, slots=True)
class FactMatch:
    """Formatted answer produced directly from approved facts."""

    answer_text: str
    sources: tuple[str, ...]
    fact_ids: tuple[str, ...]


@runtime_checkable
class FactLookup(Protocol):
    """Structured fact lookup interface for the Answer Engine hot path."""

    async def lookup(
        self,
        workspace_id: uuid.UUID,
        question: str,
        release_version: int,
    ) -> FactMatch | None: ...


def _normalize_text(value: str) -> str:
    """Normalize Unicode to NFC and casefold for consistent Bangla/English matching."""
    return unicodedata.normalize("NFC", value).casefold()


def _term_matches(question_lower: str, term: str) -> bool:
    """Use whole-word matching for Latin terms and substring matching for Bangla."""
    cleaned = _normalize_text(term.strip())
    if not cleaned:
        return False
    if cleaned.isascii():
        return re.search(rf"\b{re.escape(cleaned)}\b", question_lower) is not None
    return cleaned in question_lower


def detect_fact_intent(question: str) -> FactKind | None:
    """Detect whether a Bangla, English, or Banglish question asks for a structured fact."""
    lower = _normalize_text(question)
    if any(_term_matches(lower, term) for term in _DISPUTE_TERMS):
        return None
    for kind, terms in _INTENT_KEYWORDS:
        if any(_term_matches(lower, term) for term in terms):
            return kind
    if extract_price_range(question) != (None, None):
        return "product"
    return None


def _is_price_match(normalized: str, match: re.Match[str], *, has_price_word: bool) -> bool:
    """Reject numeric matches that refer to durations, sizes, or other non-price units."""
    if _NON_PRICE_UNIT_AFTER_RE.match(normalized[match.end() :]):
        return False
    return has_price_word or not _NON_PRICE_CONTEXT_BEFORE_RE.search(normalized[: match.start()])


def extract_price_range(question: str) -> tuple[int | None, int | None]:
    """Extract optional (min_price, max_price) BDT bounds from a question."""
    normalized = _THOUSANDS_COMMA_RE.sub("", _normalize_text(question).translate(_BANGLA_DIGITS))
    has_price_word = _PRICE_WORD_RE.search(normalized) is not None

    range_match = _RANGE_RE.search(normalized)
    if range_match and _is_price_match(normalized, range_match, has_price_word=has_price_word):
        low, high = int(range_match.group(1)), int(range_match.group(2))
        return (min(low, high), max(low, high))

    max_price: int | None = None
    min_price: int | None = None
    max_match = _MAX_PRICE_RE.search(normalized)
    if max_match and _is_price_match(normalized, max_match, has_price_word=has_price_word):
        max_price = int(max_match.group(1) or max_match.group(2))
    min_match = _MIN_PRICE_RE.search(normalized)
    if min_match and _is_price_match(normalized, min_match, has_price_word=has_price_word):
        min_price = int(min_match.group(1) or min_match.group(2))
    return (min_price, max_price)


def _matches_text(question_lower: str, fact: ApprovedFact) -> bool:
    candidates = (fact.name, fact.name_bn or "", fact.category, *fact.keywords)
    return any(_term_matches(question_lower, term) for term in candidates if term)


def _fact_contains_term(fact: ApprovedFact, term: str) -> bool:
    fields = _normalize_text(" ".join((fact.name, fact.name_bn or "", *fact.keywords)))
    return _term_matches(fields, term)


class NoOpFactLookup:
    """Default fact lookup when no facts store is configured."""

    async def lookup(
        self,
        workspace_id: uuid.UUID,
        question: str,
        release_version: int,
    ) -> FactMatch | None:
        _ = (workspace_id, question, release_version)
        return None


class InMemoryFactLookup:
    """Approved-fact and product lookup backed by an in-memory list (seed facts until F3-4)."""

    def __init__(self, facts: Sequence[ApprovedFact] = ()) -> None:
        self._facts = list(facts)

    def add(self, fact: ApprovedFact) -> None:
        self._facts.append(fact)

    async def lookup(
        self,
        workspace_id: uuid.UUID,
        question: str,
        release_version: int,
    ) -> FactMatch | None:
        intent = detect_fact_intent(question)
        if intent is None:
            return None

        question_lower = _normalize_text(question)
        is_bangla = bool(_BANGLA_RE.search(question))
        eligible = [f for f in self._facts if f.is_eligible(workspace_id, release_version)]
        if not eligible:
            return None

        if intent == "product":
            return self._lookup_products(eligible, question, question_lower, is_bangla=is_bangla)

        # Require an explicit keyword/name match; never return an unrelated single fact.
        by_kind = [f for f in eligible if f.kind == intent]
        matches = [f for f in by_kind if _matches_text(question_lower, f)]

        # If the question has an exclusion word ("outside", "বাইরে"), the fact must also have it.
        exclusions = [term for term in _EXCLUSION_TERMS if _term_matches(question_lower, term)]
        if exclusions:
            matches = [f for f in matches if all(_fact_contains_term(f, ex) for ex in exclusions)]

        if not matches:
            return None

        lines: list[str] = []
        for fact in matches:
            rendered = fact.format_for_question(is_bangla=is_bangla)
            if rendered is None:
                return None
            lines.append(rendered)

        sources = tuple(dict.fromkeys(f.source_id for f in matches))
        fact_ids = tuple(f.id for f in matches)
        return FactMatch(answer_text="\n".join(lines), sources=sources, fact_ids=fact_ids)

    def _lookup_products(
        self,
        eligible: Sequence[ApprovedFact],
        question: str,
        question_lower: str,
        *,
        is_bangla: bool,
    ) -> FactMatch | None:
        products = [f for f in eligible if f.kind == "product"]
        if not products:
            return None

        if any(_term_matches(question_lower, term) for term in _EXCLUSION_TERMS):
            return None

        min_price, max_price = extract_price_range(question)
        has_named_product = any(_matches_text(question_lower, p) for p in products)
        has_generic_word = any(_term_matches(question_lower, g) for g in _GENERIC_PRODUCT_TERMS)

        if not has_named_product and not has_generic_word:
            return None

        filtered: list[ApprovedFact] = []
        for product in products:
            if min_price is not None and (
                product.price_bdt is None or product.price_bdt < min_price
            ):
                continue
            if max_price is not None and (
                product.price_bdt is None or product.price_bdt > max_price
            ):
                continue
            if has_named_product:
                if _matches_text(question_lower, product):
                    filtered.append(product)
            elif min_price is not None or max_price is not None:
                filtered.append(product)

        if not filtered:
            return None

        lines: list[str] = []
        for product in filtered:
            rendered = product.format_for_question(is_bangla=is_bangla)
            if rendered is None:
                return None
            lines.append(rendered)

        sources = tuple(dict.fromkeys(p.source_id for p in filtered))
        fact_ids = tuple(p.id for p in filtered)
        return FactMatch(answer_text="\n".join(lines), sources=sources, fact_ids=fact_ids)
