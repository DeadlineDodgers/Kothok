"""Exact and semantic pre-verified answer cache (F4-5, FR-4.02, FR-4.11, ADR-0011)."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_question(question: str) -> str:
    """Normalize Unicode (NFC), whitespace, and ASCII casing for exact cache keys."""
    nfc = unicodedata.normalize("NFC", question.strip())
    return _WHITESPACE_RE.sub(" ", nfc).casefold()


def question_hash(question: str) -> str:
    """Return SHA-256 hex digest for a normalized question."""
    return hashlib.sha256(normalize_question(question).encode("utf-8")).hexdigest()


def build_exact_cache_key(workspace_id: uuid.UUID, release_version: int, q_hash: str) -> str:
    """Build a tenant- and release-scoped exact cache key (ADR-0026)."""
    # TODO(#84): include a vertical-rules hash in cache keys (or invalidate on rule changes)
    # before enabling production answer caching, since a new version can keep the same release.
    return f"kothok:ans:{workspace_id}:{release_version}:{q_hash}"


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Return cosine similarity in [-1, 1], or 0.0 for empty/zero/mismatched vectors."""
    if not a or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for x, y in zip(a, b, strict=True):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


@dataclass(frozen=True, slots=True)
class CachedAnswer:
    """A pre-verified cached answer pinned to a knowledge release and linked facts."""

    answer_text: str
    sources: tuple[str, ...]
    linked_fact_ids: tuple[str, ...] = ()
    release_from: int = 1
    release_to: int | None = None
    question_embedding: tuple[float, ...] = ()

    def is_valid_for_release(self, release_version: int) -> bool:
        return self.release_from <= release_version and (
            self.release_to is None or self.release_to > release_version
        )


@runtime_checkable
class AnswerCache(Protocol):
    """Exact and semantic cache interface for the Answer Engine hot path."""

    async def get_exact(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        question: str,
    ) -> CachedAnswer | None: ...

    async def get_semantic(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        query_embedding: Sequence[float],
        *,
        threshold: float = 0.92,
    ) -> CachedAnswer | None: ...

    async def invalidate_for_fact(self, workspace_id: uuid.UUID, fact_id: str) -> int: ...

    async def invalidate_for_source(self, workspace_id: uuid.UUID, source_id: str) -> int: ...


class NoOpAnswerCache:
    """Default cache implementation when no cache backend is configured."""

    async def get_exact(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        question: str,
    ) -> CachedAnswer | None:
        _ = (workspace_id, release_version, question)
        return None

    async def get_semantic(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        query_embedding: Sequence[float],
        *,
        threshold: float = 0.92,
    ) -> CachedAnswer | None:
        _ = (workspace_id, release_version, query_embedding, threshold)
        return None

    async def invalidate_for_fact(self, workspace_id: uuid.UUID, fact_id: str) -> int:
        _ = (workspace_id, fact_id)
        return 0

    async def invalidate_for_source(self, workspace_id: uuid.UUID, source_id: str) -> int:
        _ = (workspace_id, source_id)
        return 0


class InMemoryAnswerCache:
    """Tenant-, release-, and fact-aware in-memory answer cache for tests and seeds."""

    def __init__(self) -> None:
        self._exact: dict[str, CachedAnswer] = {}
        self._semantic: dict[uuid.UUID, list[CachedAnswer]] = {}

    def put(
        self,
        workspace_id: uuid.UUID,
        question: str,
        entry: CachedAnswer,
    ) -> None:
        """Store a pre-verified answer for exact and (if embedded) semantic lookup."""
        q_hash = question_hash(question)
        key = build_exact_cache_key(workspace_id, entry.release_from, q_hash)
        self._exact[key] = entry
        if entry.question_embedding:
            self._semantic.setdefault(workspace_id, []).append(entry)

    async def get_exact(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        question: str,
    ) -> CachedAnswer | None:
        q_hash = question_hash(question)
        # Check exact key for current release first, then any earlier release valid for it.
        direct = self._exact.get(build_exact_cache_key(workspace_id, release_version, q_hash))
        if direct is not None and direct.is_valid_for_release(release_version):
            return direct
        prefix = f"kothok:ans:{workspace_id}:"
        suffix = f":{q_hash}"
        for key, entry in self._exact.items():
            if (
                key.startswith(prefix)
                and key.endswith(suffix)
                and entry.is_valid_for_release(release_version)
            ):
                return entry
        return None

    async def get_semantic(
        self,
        workspace_id: uuid.UUID,
        release_version: int,
        query_embedding: Sequence[float],
        *,
        threshold: float = 0.92,
    ) -> CachedAnswer | None:
        best_entry: CachedAnswer | None = None
        best_score = threshold
        for entry in self._semantic.get(workspace_id, ()):
            if not entry.is_valid_for_release(release_version):
                continue
            score = cosine_similarity(query_embedding, entry.question_embedding)
            if score >= best_score:
                best_score = score
                best_entry = entry
        return best_entry

    async def invalidate_for_fact(self, workspace_id: uuid.UUID, fact_id: str) -> int:
        """Remove cached answers linked to a fact that changed (FR-4.11)."""
        removed = 0
        prefix = f"kothok:ans:{workspace_id}:"
        stale_keys = [
            key
            for key, entry in self._exact.items()
            if key.startswith(prefix) and fact_id in entry.linked_fact_ids
        ]
        for key in stale_keys:
            del self._exact[key]
            removed += 1

        if workspace_id in self._semantic:
            kept = [e for e in self._semantic[workspace_id] if fact_id not in e.linked_fact_ids]
            removed += len(self._semantic[workspace_id]) - len(kept)
            self._semantic[workspace_id] = kept
        return removed

    async def invalidate_for_source(self, workspace_id: uuid.UUID, source_id: str) -> int:
        """Remove cached answers whose sources include a deleted source (ADR-0026)."""
        removed = 0
        prefix = f"kothok:ans:{workspace_id}:"
        stale_keys = [
            key
            for key, entry in self._exact.items()
            if key.startswith(prefix) and source_id in entry.sources
        ]
        for key in stale_keys:
            del self._exact[key]
            removed += 1

        if workspace_id in self._semantic:
            kept = [e for e in self._semantic[workspace_id] if source_id not in e.sources]
            removed += len(self._semantic[workspace_id]) - len(kept)
            self._semantic[workspace_id] = kept
        return removed
