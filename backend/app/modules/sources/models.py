"""SQLAlchemy 2.0 models for the sources module (F2-2)."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantMixin, uuid7


class Source(TenantMixin, Base):
    """A knowledge source (website URL, uploaded file, or manual note) in a workspace."""

    __tablename__ = "source"
    __table_args__ = (
        Index("ix_source_workspace_status_created", "workspace_id", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspace.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    facts_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="none", server_default="none"
    )


class SourcePage(TenantMixin, Base):
    """One parsed or crawled page belonging to a source."""

    __tablename__ = "source_page"
    __table_args__ = (Index("ix_source_page_workspace_source", "workspace_id", "source_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source.id", ondelete="CASCADE"),
        nullable=False,
    )
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_legacy_bangla: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class KnowledgeChunk(Base):
    """One structure-aware chunk derived from a source page (F2-5, ADR-0026)."""

    __tablename__ = "knowledge_chunk"
    __table_args__ = (
        Index(
            "ix_knowledge_chunk_workspace_release",
            "workspace_id",
            "review_status",
            "release_from",
            "release_to",
        ),
        Index("ix_knowledge_chunk_workspace_source", "workspace_id", "source_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_page_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("source_page.id", ondelete="CASCADE"),
        nullable=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    heading_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    release_from: Mapped[int | None] = mapped_column(Integer, nullable=True)
    release_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    leaves_next_release: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    facts_checked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class VocabularyTerm(Base):
    """A word the workspace wants recognised, with other spellings and pronunciation (F2-6)."""

    __tablename__ = "vocabulary_term"
    __table_args__ = (
        Index("uq_vocabulary_term_ws_term", "workspace_id", text("lower(term)"), unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspace.id", ondelete="CASCADE"),
        nullable=False,
    )
    term: Mapped[str] = mapped_column(String(120), nullable=False)
    variants: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    pronunciation: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
