"""SQLAlchemy 2.0 models for extracted facts and knowledge releases (F3)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, uuid7


class ExtractedFact(Base):
    """One fact found in one text part; the same fact in two parts has two rows."""

    __tablename__ = "extracted_fact"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('price', 'charge', 'hours', 'branch', 'stock', 'product', "
            "'policy', 'contact', 'other')",
            name="kind",
        ),
        CheckConstraint("review_status IN ('pending', 'approved', 'rejected')", name="status"),
        Index("ix_extracted_fact_ws_status", "workspace_id", "review_status"),
        Index("ix_extracted_fact_ws_key", "workspace_id", "fact_key"),
        Index("ix_extracted_fact_ws_source", "workspace_id", "source_id"),
        Index("ix_extracted_fact_chunk", "chunk_id"),
        Index("ix_extracted_fact_ws_kind", "workspace_id", "kind", "release_from", "release_to"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("source.id", ondelete="CASCADE"), nullable=False
    )
    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_chunk.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    fact_key: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    name_bn: Mapped[str | None] = mapped_column(String(200))
    value_bn: Mapped[str | None] = mapped_column(Text)
    price_bdt: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str | None] = mapped_column(String(120))
    keywords: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    snippet: Mapped[str] = mapped_column(Text, nullable=False)
    # What the source said; an edit changes `value`, never this.
    extracted_value: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaces_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("extracted_fact.id", ondelete="SET NULL")
    )
    release_from: Mapped[int | None] = mapped_column(Integer)
    release_to: Mapped[int | None] = mapped_column(Integer)
    leaves_next_release: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class KnowledgeRelease(Base):
    """One numbered set of approved knowledge; the database never lets it change (ADR-0026)."""

    __tablename__ = "knowledge_release"
    __table_args__ = (
        CheckConstraint("number >= 1", name="number"),
        UniqueConstraint("workspace_id", "number", name="uq_knowledge_release_ws_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
