"""Add knowledge_chunk table with RLS, B-tree, and GIN trigram indexes (F2-5).

Revision ID: 0004_add_knowledge_chunk_table
Revises: 0003_add_source_page_table
Create Date: 2026-12-18 22:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0004_add_knowledge_chunk_table"
down_revision: str | Sequence[str] | None = "0003_add_source_page_table"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "knowledge_chunk",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_page_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("heading_path", sa.Text(), nullable=True),
        sa.Column(
            "review_status",
            sa.String(length=16),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("release_from", sa.Integer(), nullable=True),
        sa.Column("release_to", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source.id"],
            name=op.f("fk_knowledge_chunk_source_id_source"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_page_id"],
            ["source_page.id"],
            name=op.f("fk_knowledge_chunk_source_page_id_source_page"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_chunk")),
    )
    # Untyped pgvector column; F4 adds vector(N) + HNSW after F11-3 picks the model.
    op.execute("ALTER TABLE knowledge_chunk ADD COLUMN embedding vector NULL")
    op.create_index(
        "ix_knowledge_chunk_workspace_release",
        "knowledge_chunk",
        ["workspace_id", "review_status", "release_from", "release_to"],
        unique=False,
    )
    op.create_index(
        "ix_knowledge_chunk_workspace_source",
        "knowledge_chunk",
        ["workspace_id", "source_id"],
        unique=False,
    )
    op.execute(
        "CREATE INDEX ix_knowledge_chunk_content_trgm "
        "ON knowledge_chunk USING gin (content gin_trgm_ops)"
    )
    for stmt in enable_rls_sql("knowledge_chunk"):
        op.execute(stmt)


def downgrade() -> None:
    for stmt in disable_rls_sql("knowledge_chunk"):
        op.execute(stmt)
    op.execute("DROP INDEX IF EXISTS ix_knowledge_chunk_content_trgm")
    op.drop_index("ix_knowledge_chunk_workspace_source", table_name="knowledge_chunk")
    op.drop_index("ix_knowledge_chunk_workspace_release", table_name="knowledge_chunk")
    op.drop_table("knowledge_chunk")
