"""Add extracted_fact and knowledge_release tables, and review columns on F2 tables (F3-1).

Revision ID: 0007_facts_knowledge_release
Revises: 0006_add_vocabulary_term
Create Date: 2026-12-23 11:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0007_facts_knowledge_release"
down_revision: str | Sequence[str] | None = "0006_add_vocabulary_term"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FACT_INDEXES = {
    "ix_extracted_fact_ws_status": ["workspace_id", "review_status"],
    "ix_extracted_fact_ws_key": ["workspace_id", "fact_key"],
    "ix_extracted_fact_ws_source": ["workspace_id", "source_id"],
    "ix_extracted_fact_chunk": ["chunk_id"],
    "ix_extracted_fact_ws_kind": ["workspace_id", "kind", "release_from", "release_to"],
}


def _uuid(name: str, *, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "extracted_fact",
        _uuid("id"),
        _uuid("workspace_id"),
        _uuid("source_id"),
        _uuid("chunk_id"),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("fact_key", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("name_bn", sa.String(length=200), nullable=True),
        sa.Column("value_bn", sa.Text(), nullable=True),
        sa.Column("price_bdt", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.Column(
            "keywords", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
        ),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("extracted_value", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(length=16), server_default="pending", nullable=False),
        _uuid("reviewed_by", nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        _uuid("replaces_id", nullable=True),
        sa.Column("release_from", sa.Integer(), nullable=True),
        sa.Column("release_to", sa.Integer(), nullable=True),
        sa.Column(
            "leaves_next_release", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        _created_at(),
        sa.CheckConstraint(
            "kind IN ('price', 'charge', 'hours', 'branch', 'stock', 'product', "
            "'policy', 'contact', 'other')",
            name=op.f("ck_extracted_fact_kind"),
        ),
        sa.CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')",
            name=op.f("ck_extracted_fact_status"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_extracted_fact_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source.id"],
            name=op.f("fk_extracted_fact_source_id_source"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["knowledge_chunk.id"],
            name=op.f("fk_extracted_fact_chunk_id_knowledge_chunk"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["replaces_id"],
            ["extracted_fact.id"],
            name=op.f("fk_extracted_fact_replaces_id_extracted_fact"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extracted_fact")),
    )
    for name, columns in FACT_INDEXES.items():
        op.create_index(name, "extracted_fact", columns)

    op.create_table(
        "knowledge_release",
        _uuid("id"),
        _uuid("workspace_id"),
        sa.Column("number", sa.Integer(), nullable=False),
        _uuid("created_by"),
        _created_at(),
        sa.CheckConstraint("number >= 1", name=op.f("ck_knowledge_release_number")),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_knowledge_release_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_knowledge_release")),
        sa.UniqueConstraint("workspace_id", "number", name="uq_knowledge_release_ws_number"),
    )

    for table in ("extracted_fact", "knowledge_release"):
        for stmt in enable_rls_sql(table):
            op.execute(stmt)
    # Default privileges give app full access, so take back what must stay immutable.
    op.execute("REVOKE UPDATE, DELETE ON knowledge_release FROM app")

    for column in ("leaves_next_release", "facts_checked"):
        op.add_column(
            "knowledge_chunk",
            sa.Column(column, sa.Boolean(), server_default=sa.text("false"), nullable=False),
        )
    op.add_column(
        "source",
        sa.Column("facts_status", sa.String(length=16), server_default="none", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("source", "facts_status")
    for column in ("facts_checked", "leaves_next_release"):
        op.drop_column("knowledge_chunk", column)
    for table in ("knowledge_release", "extracted_fact"):
        for stmt in disable_rls_sql(table):
            op.execute(stmt)
        op.drop_table(table)
