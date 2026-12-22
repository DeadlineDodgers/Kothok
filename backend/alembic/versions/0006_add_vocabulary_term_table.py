"""Add vocabulary_term table with a unique term per workspace and RLS policy (F2-6).

Revision ID: 0006_add_vocabulary_term
Revises: 0005_agent_version_audit_log
Create Date: 2026-12-22 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0006_add_vocabulary_term"
down_revision: str | Sequence[str] | None = "0005_agent_version_audit_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vocabulary_term",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("term", sa.String(length=120), nullable=False),
        sa.Column("variants", postgresql.JSONB(), nullable=False),
        sa.Column("pronunciation", sa.String(length=200), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vocabulary_term")),
    )
    op.create_index(
        "uq_vocabulary_term_ws_term",
        "vocabulary_term",
        ["workspace_id", sa.text("lower(term)")],
        unique=True,
    )
    for stmt in enable_rls_sql("vocabulary_term"):
        op.execute(stmt)


def downgrade() -> None:
    for stmt in disable_rls_sql("vocabulary_term"):
        op.execute(stmt)
    op.drop_table("vocabulary_term")
