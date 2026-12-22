"""SQLAlchemy 2.0 models for agent versions and the shared audit log (F5-2)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, uuid7


class AgentVersion(Base):
    """One saved agent configuration; the database only lets status and approval change."""

    __tablename__ = "agent_version"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'not_ready', 'needs_fixes', 'ready', 'live', 'retired')",
            name="status",
        ),
        UniqueConstraint("workspace_id", "version_number", name="uq_agent_version_ws_number"),
        Index("ix_agent_version_ws_status", "workspace_id", "status"),
        Index(
            "uq_agent_version_ws_live",
            "workspace_id",
            unique=True,
            postgresql_where=text("status = 'live'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    vertical: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    tone: Mapped[str] = mapped_column(String(16), nullable=False)
    voice: Mapped[str] = mapped_column(String(80), nullable=False)
    greeting: Mapped[str] = mapped_column(String(500), nullable=False)
    languages: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    knowledge_release: Mapped[int] = mapped_column(Integer, nullable=False)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    reviewer_approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reviewer_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuditLog(Base):
    """Append-only record of who changed what (NFR-S-06)."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_ws_created", "workspace_id", text("created_at DESC")),
        Index("ix_audit_log_ws_entity", "workspace_id", "entity_type", "entity_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspace.id", ondelete="CASCADE"), nullable=False
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
