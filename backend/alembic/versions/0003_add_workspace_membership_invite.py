"""Add workspace, membership, and invite tables with RLS and narrow lookup functions.

Revision ID: 0003_workspace_membership
Revises: 0002_add_source_table
Create Date: 2026-12-18 18:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.core.rls import disable_rls_sql, enable_rls_sql

revision: str = "0003_workspace_membership"
down_revision: str | Sequence[str] | None = "0002_add_source_table"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "workspace",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("website_url", sa.String(length=500), nullable=False),
        sa.Column("vertical", sa.String(length=32), nullable=False),
        sa.Column("languages", postgresql.ARRAY(sa.String(length=10)), nullable=False),
        sa.Column("timezone", sa.String(length=64), server_default="Asia/Dhaka", nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workspace")),
    )

    op.create_table(
        "membership",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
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
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_membership_user_id_app_user"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_membership_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership")),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_membership_ws_user"),
    )
    op.create_index(op.f("ix_membership_user_id"), "membership", ["user_id"], unique=False)
    op.create_index(
        op.f("ix_membership_workspace_id"), "membership", ["workspace_id"], unique=False
    )

    op.create_table(
        "invite",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("invited_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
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
            ["invited_by"],
            ["app_user.id"],
            name=op.f("fk_invite_invited_by_app_user"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspace.id"],
            name=op.f("fk_invite_workspace_id_workspace"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invite")),
        sa.UniqueConstraint("workspace_id", "email", name="uq_invite_ws_email"),
    )
    op.create_index(op.f("ix_invite_workspace_id"), "invite", ["workspace_id"], unique=False)

    # RLS: workspace (current workspace OR read-only user membership lookup per ADR-0007)
    op.execute("ALTER TABLE workspace ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_select ON workspace FOR SELECT USING ("
        "id = NULLIF(current_setting('app.workspace_id', true), '')::uuid "
        "OR EXISTS (SELECT 1 FROM membership m WHERE m.workspace_id = workspace.id "
        "AND m.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid))"
    )
    op.execute(
        "CREATE POLICY workspace_modify ON workspace FOR UPDATE "
        "USING (id = NULLIF(current_setting('app.workspace_id', true), '')::uuid) "
        "WITH CHECK (id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # RLS: membership (workspace_id OR read-only own user_id)
    op.execute("ALTER TABLE membership ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE membership FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY membership_select ON membership FOR SELECT USING ("
        "workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid "
        "OR user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)"
    )
    op.execute(
        "CREATE POLICY membership_write ON membership FOR ALL "
        "USING (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid) "
        "WITH CHECK (workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid)"
    )

    # RLS: invite (strictly workspace_id)
    for stmt in enable_rls_sql("invite"):
        op.execute(stmt)

    # Update app_user SELECT policy so members in the active workspace can see teammates
    op.execute("DROP POLICY IF EXISTS app_user_self_select ON app_user")
    op.execute(
        "CREATE POLICY app_user_self_select ON app_user FOR SELECT USING ("
        "id = NULLIF(current_setting('app.user_id', true), '')::uuid "
        "OR EXISTS (SELECT 1 FROM membership m WHERE m.user_id = app_user.id "
        "AND m.workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid))"
    )

    # Grant auth_definer access to new tables for narrow SECURITY DEFINER helpers
    op.execute("GRANT SELECT, INSERT, UPDATE ON workspace, membership, invite TO auth_definer")

    op.execute(
        """
        CREATE OR REPLACE FUNCTION create_workspace_for_user(
            p_workspace_id uuid,
            p_membership_id uuid,
            p_user_id uuid,
            p_name text,
            p_website_url text,
            p_vertical text,
            p_languages text[],
            p_timezone text
        ) RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            INSERT INTO workspace (id, name, website_url, vertical, languages, timezone)
            VALUES (p_workspace_id, p_name, p_website_url, p_vertical, p_languages, p_timezone);

            INSERT INTO membership (id, workspace_id, user_id, role)
            VALUES (p_membership_id, p_workspace_id, p_user_id, 'owner');

            RETURN p_workspace_id;
        END;
        $$;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION accept_pending_invites(
            p_email text,
            p_user_id uuid
        ) RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            v_count integer := 0;
            v_row record;
        BEGIN
            FOR v_row IN
                SELECT id, workspace_id, role
                FROM invite
                WHERE lower(email) = lower(p_email) AND accepted_at IS NULL
            LOOP
                INSERT INTO membership (id, workspace_id, user_id, role)
                VALUES (v_row.id, v_row.workspace_id, p_user_id, v_row.role)
                ON CONFLICT (workspace_id, user_id) DO NOTHING;

                UPDATE invite SET accepted_at = now(), updated_at = now()
                WHERE id = v_row.id;

                v_count := v_count + 1;
            END LOOP;
            RETURN v_count;
        END;
        $$;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION switch_session_workspace(
            p_token_hash text,
            p_user_id uuid,
            p_workspace_id uuid
        ) RETURNS text
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            v_role text;
        BEGIN
            SELECT m.role INTO v_role
            FROM membership m
            WHERE m.workspace_id = p_workspace_id AND m.user_id = p_user_id
            LIMIT 1;

            IF v_role IS NULL THEN
                RETURN NULL;
            END IF;

            UPDATE session
            SET workspace_id = p_workspace_id
            WHERE token_hash = p_token_hash
              AND user_id = p_user_id
              AND revoked_at IS NULL
              AND expires_at > now();

            RETURN v_role;
        END;
        $$;
        """
    )

    op.execute("DROP FUNCTION IF EXISTS resolve_session(text)")
    op.execute(
        """
        CREATE FUNCTION resolve_session(p_token_hash text)
        RETURNS TABLE(
            session_id uuid,
            user_id uuid,
            workspace_id uuid,
            email text,
            name text,
            role text
        )
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT s.id, s.user_id, s.workspace_id, u.email, u.name, m.role
            FROM session s
            JOIN app_user u ON u.id = s.user_id
            LEFT JOIN membership m
              ON m.workspace_id = s.workspace_id AND m.user_id = s.user_id
            WHERE s.token_hash = p_token_hash
              AND s.revoked_at IS NULL
              AND s.expires_at > now()
            LIMIT 1;
        $$;
        """
    )

    for sig in (
        "create_workspace_for_user(uuid, uuid, uuid, text, text, text, text[], text)",
        "accept_pending_invites(text, uuid)",
        "switch_session_workspace(text, uuid, uuid)",
        "resolve_session(text)",
    ):
        op.execute(f"ALTER FUNCTION {sig} OWNER TO auth_definer")
        op.execute(f"REVOKE ALL ON FUNCTION {sig} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {sig} TO app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS switch_session_workspace(text, uuid, uuid)")
    op.execute("DROP FUNCTION IF EXISTS accept_pending_invites(text, uuid)")
    op.execute(
        "DROP FUNCTION IF EXISTS create_workspace_for_user("
        "uuid, uuid, uuid, text, text, text, text[], text)"
    )
    op.execute("DROP FUNCTION IF EXISTS resolve_session(text)")
    op.execute(
        """
        CREATE FUNCTION resolve_session(p_token_hash text)
        RETURNS TABLE(
            session_id uuid,
            user_id uuid,
            workspace_id uuid,
            email text,
            name text
        )
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            SELECT s.id, s.user_id, s.workspace_id, u.email, u.name
            FROM session s
            JOIN app_user u ON u.id = s.user_id
            WHERE s.token_hash = p_token_hash
              AND s.revoked_at IS NULL
              AND s.expires_at > now()
            LIMIT 1;
        $$;
        """
    )
    op.execute("ALTER FUNCTION resolve_session(text) OWNER TO auth_definer")
    op.execute("REVOKE ALL ON FUNCTION resolve_session(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION resolve_session(text) TO app")

    op.execute("REVOKE ALL PRIVILEGES ON workspace, membership, invite FROM auth_definer")
    op.execute("DROP POLICY IF EXISTS app_user_self_select ON app_user")
    op.execute(
        "CREATE POLICY app_user_self_select ON app_user FOR SELECT "
        "USING (id = NULLIF(current_setting('app.user_id', true), '')::uuid)"
    )

    for stmt in disable_rls_sql("invite"):
        op.execute(stmt)
    op.execute("DROP POLICY IF EXISTS membership_write ON membership")
    op.execute("DROP POLICY IF EXISTS membership_select ON membership")
    op.execute("ALTER TABLE membership NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE membership DISABLE ROW LEVEL SECURITY")

    op.execute("DROP POLICY IF EXISTS workspace_modify ON workspace")
    op.execute("DROP POLICY IF EXISTS workspace_select ON workspace")
    op.execute("ALTER TABLE workspace NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE workspace DISABLE ROW LEVEL SECURITY")

    op.drop_index(op.f("ix_invite_workspace_id"), table_name="invite")
    op.drop_table("invite")
    op.drop_index(op.f("ix_membership_workspace_id"), table_name="membership")
    op.drop_index(op.f("ix_membership_user_id"), table_name="membership")
    op.drop_table("membership")
    op.drop_table("workspace")
