"""Pydantic v2 contracts for facts, source text approval, and knowledge releases (F3-1)."""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.modules.sources.schemas import NoteText, ShortText, Term

FactKind = Literal[
    "price", "charge", "hours", "branch", "stock", "product", "policy", "contact", "other"
]
ReviewStatus = Literal["pending", "approved", "rejected"]
FactsStatus = Literal["none", "processing", "done", "partial", "failed"]
HeldBackReason = Literal["fact_rejected", "fact_edited", "open_conflict", "same_sentence"]
FactAction = Literal["fact.approved", "fact.edited", "fact.rejected"]
FactValue = Annotated[NoteText, StringConstraints(max_length=1000)]


class FactSource(BaseModel):
    """One source of a fact, with the sentence that supports it (FR-3.02)."""

    source_id: uuid.UUID
    title: str
    snippet: str


class FactRead(BaseModel):
    """One fact; rows with the same key and value are shown together."""

    id: uuid.UUID
    kind: FactKind
    fact_key: str
    name: str
    value: str
    name_bn: str | None = None
    value_bn: str | None = None
    price_bdt: int | None = None
    category: str | None = None
    keywords: list[str] = Field(default_factory=list)
    review_status: ReviewStatus
    in_use: bool = Field(description="Part of the newest knowledge release")
    leaves_next_release: bool = False
    replaces_id: uuid.UUID | None = Field(
        default=None, description="The released fact this one takes the place of"
    )
    conflicts_with: list[uuid.UUID] = Field(default_factory=list)
    sources: list[FactSource]
    reviewed_by: uuid.UUID | None = None
    reviewed_at: datetime | None = None


class FactListResponse(BaseModel):
    """One page of facts, with the total number that match."""

    items: list[FactRead]
    total: int


class MissingFactRead(BaseModel):
    """A fact the vertical expects, but no source contains (FR-3.03)."""

    fact_key: str
    kind: FactKind
    name: str
    name_bn: str


class MissingFactListResponse(BaseModel):
    """List wrapper for missing facts."""

    items: list[MissingFactRead]


class FactUpdate(BaseModel):
    """Request body to edit a fact; `value`, `value_bn`, and `price_bdt` change together."""

    model_config = ConfigDict(extra="forbid")

    name: ShortText | None = None
    value: FactValue | None = None
    name_bn: ShortText | None = None
    value_bn: FactValue | None = None
    price_bdt: int | None = Field(default=None, ge=0, le=2_000_000_000)
    category: Term | None = None
    keywords: list[Term] | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _has_a_real_change(self) -> "FactUpdate":
        if not self.model_fields_set:
            raise PydanticCustomError("no_changes", "Send at least one field to change")
        for field in ("name", "value", "keywords"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise PydanticCustomError("field_required", "This field cannot be empty")
        return self


class FactApprove(BaseModel):
    """Request body to approve a fact, and optionally settle its conflict."""

    model_config = ConfigDict(extra="forbid")

    replace_others: bool = False


class FactHistoryEntry(BaseModel):
    """One decision about a fact (FR-3.07)."""

    action: FactAction
    actor_id: uuid.UUID
    actor_role: str
    details: dict[str, Any]
    created_at: datetime


class FactHistoryResponse(BaseModel):
    """Decisions about one fact, newest first."""

    items: list[FactHistoryEntry]


class TextPart(BaseModel):
    """One part of a source's text."""

    chunk_id: uuid.UUID
    source_id: uuid.UUID
    source_title: str
    text: str


class HeldBackPart(TextPart):
    """A text part the next release will not use, and why (design §6.3)."""

    reasons: list[HeldBackReason] = Field(min_length=1)


class SourceTextPage(BaseModel):
    """One page of a source, as the reviewer reads it."""

    id: uuid.UUID
    title: str | None = None
    text: str
    is_legacy_bangla: bool = False


class SourceTextRead(BaseModel):
    """The full text of a source and its review state (FR-3.08)."""

    source_id: uuid.UUID
    title: str
    review_status: ReviewStatus
    in_use: bool = Field(description="Part of the newest knowledge release")
    leaves_next_release: bool = False
    facts_status: FactsStatus
    pages: list[SourceTextPage]
    held_back: list[HeldBackPart]
    not_checked: list[TextPart] = Field(description="Parts where looking for facts failed")


class ReleaseWarning(TextPart):
    """A text part with the same number as a held-back fact, but in another sentence."""

    fact_id: uuid.UUID
    number: str


class ReleasePreview(BaseModel):
    """What "Update knowledge" would change (FR-5.07)."""

    current_number: int = Field(description="0 means there is no release yet")
    next_number: int
    facts_added: int
    facts_removed: int
    text_parts_added: int
    text_parts_removed: int
    pending_facts: int = Field(description="Unchecked facts inside approved text")
    held_back: list[HeldBackPart]
    warnings: list[ReleaseWarning]
    newer_draft_exists: bool = Field(description="If true, `settings_from` is required")


class ReleaseCreate(BaseModel):
    """Request body for "Update knowledge"."""

    model_config = ConfigDict(extra="forbid")

    settings_from: Literal["live", "newest"] | None = None


class KnowledgeReleaseRead(BaseModel):
    """One numbered knowledge release, and the draft agent version made for it."""

    id: uuid.UUID
    number: int
    agent_version_id: uuid.UUID | None = None
    created_by: uuid.UUID
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ReleasedFact:
    """One approved fact of a release, for the fact lookup in F4."""

    id: uuid.UUID
    kind: FactKind
    fact_key: str
    name: str
    value: str
    source_ids: tuple[uuid.UUID, ...]
    name_bn: str | None = None
    value_bn: str | None = None
    price_bdt: int | None = None
    category: str | None = None
    keywords: tuple[str, ...] = ()
