"""Add source table with workspace_id index and RLS policy (F2-2).

Revision ID: 0002_add_source_table
Revises: 0002_app_user_session
Create Date: 2026-12-18 17:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0002_add_source_table"
down_revision: str | Sequence[str] | None = "0002_app_user_session"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        # TODO(#33): add FK to workspace once the workspace table exists in F1-3.
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(length=2000), nullable=True),
        sa.Column("s3_key", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("error_reason", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source")),
    )
    op.create_index(
        "ix_source_workspace_status_created",
        "source",
        ["workspace_id", "status", "created_at"],
        unique=False,
    )
    for stmt in enable_rls_sql("source"):
        op.execute(stmt)


def downgrade() -> None:
    for stmt in disable_rls_sql("source"):
        op.execute(stmt)
    op.drop_index("ix_source_workspace_status_created", table_name="source")
    op.drop_table("source")
