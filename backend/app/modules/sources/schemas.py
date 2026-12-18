"""Pydantic v2 request and response contracts for sources and vocabulary (F2-1)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, UrlConstraints

SourceKind = Literal["url", "file", "manual"]
SourceStatus = Literal["pending", "processing", "done", "failed"]
HttpOrHttpsUrl = Annotated[
    HttpUrl,
    UrlConstraints(allowed_schemes=["http", "https"], max_length=2000),
]


class SourceUrlCreate(BaseModel):
    """Request body for adding a website URL source."""

    model_config = ConfigDict(extra="forbid")

    url: HttpOrHttpsUrl
    title: str | None = Field(default=None, min_length=1, max_length=200)


class SourceManualCreate(BaseModel):
    """Request body for adding a manual note source."""

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=50_000)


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

    term: str = Field(min_length=1, max_length=120)
    variants: list[str] = Field(default_factory=list)
    pronunciation: str | None = Field(default=None, max_length=200)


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
