"""Add source_page table with workspace index and RLS policy (F2-3).

Revision ID: 0003_add_source_page_table
Revises: 0003_workspace_membership
Create Date: 2026-12-19 10:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0003_add_source_page_table"
down_revision: str | Sequence[str] | None = "0003_workspace_membership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_page",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column(
            "is_legacy_bangla",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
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
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source.id"],
            name=op.f("fk_source_page_source_id_source"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_page")),
    )
    op.create_index(
        "ix_source_page_workspace_source",
        "source_page",
        ["workspace_id", "source_id"],
        unique=False,
    )
    for stmt in enable_rls_sql("source_page"):
        op.execute(stmt)


def downgrade() -> None:
    for stmt in disable_rls_sql("source_page"):
        op.execute(stmt)
    op.drop_index("ix_source_page_workspace_source", table_name="source_page")
    op.drop_table("source_page")
