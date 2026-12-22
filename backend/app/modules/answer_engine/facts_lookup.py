"""Structured fact-intent lookup and e-commerce product filtering (F4-5, FR-4.03, VR-E-02)."""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

FactKind = Literal["price", "charge", "hours", "branch", "stock", "product"]

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_RANGE_RE = re.compile(r"(\d+)\s*(?:-|to|থেকে)\s*(\d+)", re.IGNORECASE)
_MAX_PRICE_RE = re.compile(r"(?:under|below|max|<=?)\s*(\d+)|(\d+)\s*(?:টাকার)?\s*(?:নিচে|কম)", re.I)
_MIN_PRICE_RE = re.compile(r"(?:above|over|min|>=?)\s*(\d+)|(\d+)\s*(?:টাকার)?\s*(?:উপরে|বেশি)", re.I)

_INTENT_KEYWORDS: tuple[tuple[FactKind, tuple[str, ...]], ...] = (
    ("charge", ("ডেলিভারি চার্জ", "delivery charge", "shipping", "delivery fee", "চার্জ")),
    ("hours", ("কখন খোলা", "hours", "open", "close", "timing", "সময়")),
    ("branch", ("শাখা", "branch", "ঠিকানা", "address", "location", "শোরুম")),
    ("stock", ("স্টক", "stock", "available", "আছে কি")),
    ("product", ("category", "ক্যাটাগরি", "product", "পণ্য", "under", "below", "নিচে", "তালিকা")),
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


def detect_fact_intent(question: str) -> FactKind | None:
    """Detect whether a Bangla, English, or Banglish question asks for a structured fact."""
    lower = question.casefold()
    for kind, terms in _INTENT_KEYWORDS:
        if any(term in lower for term in terms):
            return kind
    return None


def extract_price_range(question: str) -> tuple[int | None, int | None]:
    """Extract optional (min_price, max_price) BDT bounds from a question."""
    normalized = question.translate(_BANGLA_DIGITS)
    range_match = _RANGE_RE.search(normalized)
    if range_match:
        low, high = int(range_match.group(1)), int(range_match.group(2))
        return (min(low, high), max(low, high))

    max_price: int | None = None
    min_price: int | None = None
    max_match = _MAX_PRICE_RE.search(normalized)
    if max_match:
        max_price = int(max_match.group(1) or max_match.group(2))
    min_match = _MIN_PRICE_RE.search(normalized)
    if min_match:
        min_price = int(min_match.group(1) or min_match.group(2))
    return (min_price, max_price)


def _matches_text(question_lower: str, fact: ApprovedFact) -> bool:
    candidates = (fact.name, fact.category, *fact.keywords)
    return any(term and term.casefold() in question_lower for term in candidates)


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

        question_lower = question.casefold()
        eligible = [f for f in self._facts if f.is_eligible(workspace_id, release_version)]
        if not eligible:
            return None

        if intent == "product":
            return self._lookup_products(eligible, question, question_lower)

        # Prefer exact kind + keyword match; fall back to a unique fact of the same kind.
        by_kind = [f for f in eligible if f.kind == intent]
        keyword_hits = [f for f in by_kind if _matches_text(question_lower, f)]
        matches = keyword_hits if keyword_hits else (by_kind if len(by_kind) == 1 else [])
        if not matches:
            return None

        lines = [f"{f.name}: {f.value}" for f in matches]
        sources = tuple(dict.fromkeys(f.source_id for f in matches))
        fact_ids = tuple(f.id for f in matches)
        return FactMatch(answer_text="\n".join(lines), sources=sources, fact_ids=fact_ids)

    def _lookup_products(
        self,
        eligible: Sequence[ApprovedFact],
        question: str,
        question_lower: str,
    ) -> FactMatch | None:
        products = [f for f in eligible if f.kind == "product"]
        if not products:
            return None

        min_price, max_price = extract_price_range(question)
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
            text_ok = _matches_text(question_lower, product)
            if text_ok or min_price is not None or max_price is not None:
                filtered.append(product)

        if not filtered:
            return None
        lines = [f"{p.name}: {p.value}" for p in filtered]
        sources = tuple(dict.fromkeys(p.source_id for p in filtered))
        fact_ids = tuple(p.id for p in filtered)
        return FactMatch(answer_text="\n".join(lines), sources=sources, fact_ids=fact_ids)
