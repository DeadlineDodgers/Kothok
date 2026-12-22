"""Pydantic v2 request and response contracts for sources and vocabulary (F2-1)."""

import unicodedata
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    UrlConstraints,
    model_validator,
)

SourceKind = Literal["url", "file", "manual"]
SourceStatus = Literal["pending", "processing", "done", "failed"]
HttpOrHttpsUrl = Annotated[
    HttpUrl,
    UrlConstraints(allowed_schemes=["http", "https"], max_length=2000),
]


def _clean_text(value: Any) -> Any:
    """Normalize Bangla to NFC (NFR-L-02) and drop NUL, which PostgreSQL cannot store."""
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value.replace("\x00", ""))
    return value


# Cleaning runs before the length checks, because NFC can make Bangla text longer.
Term = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    BeforeValidator(_clean_text),
]
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    BeforeValidator(_clean_text),
]
NoteText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000),
    BeforeValidator(_clean_text),
]


class SourceUrlCreate(BaseModel):
    """Request body for adding a website URL source."""

    model_config = ConfigDict(extra="forbid")

    url: HttpOrHttpsUrl
    title: str | None = Field(default=None, min_length=1, max_length=200)


class SourceManualCreate(BaseModel):
    """Request body for adding a manual note source."""

    model_config = ConfigDict(extra="forbid")

    title: ShortText
    content: NoteText


class SourceRead(BaseModel):
    """Public representation of a knowledge source."""

    id: uuid.UUID
    workspace_id: uuid.UUID
    kind: SourceKind
    title: str
    url: str | None = None
    s3_key: str | None = None
    status: SourceStatus
    error_reason: str | None = None
    page_count: int = 0
    created_at: datetime
    updated_at: datetime


class SourceListResponse(BaseModel):
    """List wrapper for workspace sources."""

    items: list[SourceRead]


class VocabularyCreate(BaseModel):
    """Request body for adding a domain vocabulary term."""

    model_config = ConfigDict(extra="forbid")

    term: Term
    variants: list[Term] = Field(default_factory=list, max_length=20)
    pronunciation: ShortText | None = None

    @model_validator(mode="after")
    def _drop_repeated_variants(self) -> "VocabularyCreate":
        unique = {variant.casefold(): variant for variant in reversed(self.variants)}
        unique.pop(self.term.casefold(), None)
        self.variants = list(reversed(unique.values()))
        return self


class VocabularyRead(BaseModel):
    """Public representation of a vocabulary term."""

    id: uuid.UUID
    workspace_id: uuid.UUID
    term: str
    variants: list[str]
    pronunciation: str | None = None
    created_at: datetime


class VocabularyListResponse(BaseModel):
    """List wrapper for workspace vocabulary terms."""

    items: list[VocabularyRead]
