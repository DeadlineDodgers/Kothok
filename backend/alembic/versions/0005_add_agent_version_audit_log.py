"""Add immutable agent_version and append-only audit_log tables (F5-2).

Revision ID: 0005_agent_version_audit_log
Revises: 0004_add_knowledge_chunk_table
Create Date: 2026-12-22 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0005_agent_version_audit_log"
down_revision: str | Sequence[str] | None = "0004_add_knowledge_chunk_table"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_version",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("vertical", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("tone", sa.String(length=16), nullable=False),
        sa.Column("voice", sa.String(length=80), nullable=False),
        sa.Column("greeting", sa.String(length=500), nullable=False),
        sa.Column("languages", postgresql.JSONB(), nullable=False),
        sa.Column("knowledge_release", sa.Integer(), nullable=False),
        sa.Column("config_snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="draft", nullable=False),
        sa.Column("reviewer_approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewer_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'not_ready', 'needs_fixes', 'ready', 'live', 'retired')",
            name=op.f("ck_agent_version_status"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_agent_version_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_version")),
        sa.UniqueConstraint("workspace_id", "version_number", name="uq_agent_version_ws_number"),
    )
    op.create_index("ix_agent_version_ws_status", "agent_version", ["workspace_id", "status"])
    op.create_index(
        "uq_agent_version_ws_live",
        "agent_version",
        ["workspace_id"],
        unique=True,
        postgresql_where=sa.text("status = 'live'"),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_role", sa.String(length=16), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_audit_log_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_log")),
    )
    op.create_index(
        "ix_audit_log_ws_created", "audit_log", ["workspace_id", sa.text("created_at DESC")]
    )
    op.create_index(
        "ix_audit_log_ws_entity", "audit_log", ["workspace_id", "entity_type", "entity_id"]
    )

    for table in ("agent_version", "audit_log"):
        for stmt in enable_rls_sql(table):
            op.execute(stmt)
        # Default privileges give app full access, so take back what must stay immutable.
        op.execute(f"REVOKE UPDATE, DELETE ON {table} FROM app")
    op.execute(
        "GRANT UPDATE (status, reviewer_approved_by, reviewer_approved_at) ON agent_version TO app"
    )


def downgrade() -> None:
    for table in ("audit_log", "agent_version"):
        for stmt in disable_rls_sql(table):
            op.execute(stmt)
        op.drop_table(table)
