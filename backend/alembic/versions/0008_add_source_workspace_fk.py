"""Add ON DELETE CASCADE foreign keys from source and vocabulary_term to workspace (#54).

Revision ID: 0008_source_workspace_fk
Revises: 0007_facts_knowledge_release
Create Date: 2026-12-23 11:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008_source_workspace_fk"
down_revision: str | Sequence[str] | None = "0007_facts_knowledge_release"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM source WHERE NOT EXISTS ("
        "SELECT 1 FROM workspace w WHERE w.id = source.workspace_id)"
    )
    op.execute(
        "DELETE FROM vocabulary_term WHERE NOT EXISTS ("
        "SELECT 1 FROM workspace w WHERE w.id = vocabulary_term.workspace_id)"
    )
    op.create_foreign_key(
        op.f("fk_source_workspace_id_workspace"),
        "source",
        "workspace",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        op.f("fk_vocabulary_term_workspace_id_workspace"),
        "vocabulary_term",
        "workspace",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_vocabulary_term_workspace_id_workspace"),
        "vocabulary_term",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_source_workspace_id_workspace"),
        "source",
        type_="foreignkey",
    )
