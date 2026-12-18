"""Add app_user and session tables with RLS and narrow auth functions.

Revision ID: 0002_app_user_session
Revises: 0001_rls_probes
Create Date: 2026-12-18 11:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_app_user_session"
down_revision: str | Sequence[str] | None = "0001_rls_probes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "app_user",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("google_sub", sa.String(length=255), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_user")),
        sa.UniqueConstraint("email", name=op.f("uq_app_user_email")),
        sa.UniqueConstraint("google_sub", name=op.f("uq_app_user_google_sub")),
    )
    op.create_index(op.f("ix_app_user_email"), "app_user", ["email"], unique=False)

    op.create_table(
        "session",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("fk_session_user_id_app_user"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_session_token_hash")),
    )
    op.create_index(op.f("ix_session_user_id"), "session", ["user_id"], unique=False)
    op.create_index(op.f("ix_session_token_hash"), "session", ["token_hash"], unique=False)

    # RLS: users can see only their own app_user and session rows via app.user_id
    op.execute("ALTER TABLE app_user ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app_user FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY app_user_self_select ON app_user FOR SELECT "
        "USING (id = NULLIF(current_setting('app.user_id', true), '')::uuid)"
    )

    op.execute("ALTER TABLE session ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE session FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY session_self_access ON session "
        "USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid) "
        "WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)"
    )

    # Narrow SECURITY DEFINER functions for sign-in and session resolution (ADR-0007)
    op.execute(
        """
        CREATE OR REPLACE FUNCTION upsert_google_user(
            p_id uuid,
            p_email text,
            p_name text,
            p_google_sub text
        ) RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            v_user_id uuid;
        BEGIN
            SELECT id INTO v_user_id
            FROM app_user
            WHERE google_sub = p_google_sub OR email = lower(p_email)
            LIMIT 1;

            IF v_user_id IS NULL THEN
                INSERT INTO app_user (id, email, name, google_sub)
                VALUES (p_id, lower(p_email), p_name, p_google_sub)
                RETURNING id INTO v_user_id;
            ELSE
                UPDATE app_user
                SET email = lower(p_email), name = p_name, google_sub = p_google_sub,
                    updated_at = now()
                WHERE id = v_user_id;
            END IF;

            RETURN v_user_id;
        END;
        $$;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION create_user_session(
            p_id uuid,
            p_user_id uuid,
            p_token_hash text,
            p_expires_at timestamptz,
            p_workspace_id uuid DEFAULT NULL
        ) RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        BEGIN
            INSERT INTO session (id, user_id, workspace_id, token_hash, expires_at)
            VALUES (p_id, p_user_id, p_workspace_id, p_token_hash, p_expires_at);
            RETURN p_id;
        END;
        $$;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION resolve_session(p_token_hash text)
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

    op.execute(
        """
        CREATE OR REPLACE FUNCTION revoke_user_session(p_token_hash text)
        RETURNS void
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
            UPDATE session
            SET revoked_at = now()
            WHERE token_hash = p_token_hash AND revoked_at IS NULL;
        $$;
        """
    )

    op.execute("GRANT EXECUTE ON FUNCTION upsert_google_user(uuid, text, text, text) TO app")
    op.execute(
        "GRANT EXECUTE ON FUNCTION create_user_session(uuid, uuid, text, timestamptz, uuid) TO app"
    )
    op.execute("GRANT EXECUTE ON FUNCTION resolve_session(text) TO app")
    op.execute("GRANT EXECUTE ON FUNCTION revoke_user_session(text) TO app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS revoke_user_session(text)")
    op.execute("DROP FUNCTION IF EXISTS resolve_session(text)")
    op.execute("DROP FUNCTION IF EXISTS create_user_session(uuid, uuid, text, timestamptz, uuid)")
    op.execute("DROP FUNCTION IF EXISTS upsert_google_user(uuid, text, text, text)")
    op.execute("DROP POLICY IF EXISTS session_self_access ON session")
    op.execute("ALTER TABLE session NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE session DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS app_user_self_select ON app_user")
    op.execute("ALTER TABLE app_user NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app_user DISABLE ROW LEVEL SECURITY")
    op.drop_index(op.f("ix_session_token_hash"), table_name="session")
    op.drop_index(op.f("ix_session_user_id"), table_name="session")
    op.drop_table("session")
    op.drop_index(op.f("ix_app_user_email"), table_name="app_user")
    op.drop_table("app_user")
