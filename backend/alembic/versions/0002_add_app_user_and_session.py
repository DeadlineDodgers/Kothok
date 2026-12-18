"""Add app_user and session tables with RLS and hardened SECURITY DEFINER functions.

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
        sa.Column("google_sub", sa.String(length=255), nullable=True),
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

    # NOLOGIN + BYPASSRLS owner role for narrow SECURITY DEFINER functions (ADR-0007)
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'auth_definer') THEN
                CREATE ROLE auth_definer NOLOGIN BYPASSRLS;
            END IF;
        END
        $$;
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO auth_definer")
    op.execute("GRANT SELECT, INSERT, UPDATE ON app_user, session TO auth_definer")

    op.execute(
        """
        CREATE OR REPLACE FUNCTION upsert_app_user(
            p_id uuid,
            p_google_sub text,
            p_email text,
            p_name text
        ) RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = public, pg_temp
        AS $$
        DECLARE
            v_user_id uuid;
            v_existing_sub text;
        BEGIN
            SELECT id INTO v_user_id
            FROM app_user
            WHERE google_sub = p_google_sub
            LIMIT 1;

            IF v_user_id IS NOT NULL THEN
                UPDATE app_user
                SET email = lower(p_email), name = p_name, updated_at = now()
                WHERE id = v_user_id;
                RETURN v_user_id;
            END IF;

            SELECT id, google_sub INTO v_user_id, v_existing_sub
            FROM app_user
            WHERE email = lower(p_email)
            LIMIT 1;

            IF v_user_id IS NULL THEN
                INSERT INTO app_user (id, email, name, google_sub)
                VALUES (p_id, lower(p_email), p_name, p_google_sub)
                RETURNING id INTO v_user_id;
                RETURN v_user_id;
            END IF;

            IF v_existing_sub IS NOT NULL AND v_existing_sub <> p_google_sub THEN
                RAISE EXCEPTION 'Email already linked to another Google account'
                    USING ERRCODE = 'unique_violation';
            END IF;

            UPDATE app_user
            SET google_sub = p_google_sub, name = p_name, updated_at = now()
            WHERE id = v_user_id;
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

    for sig in (
        "upsert_app_user(uuid, text, text, text)",
        "create_user_session(uuid, uuid, text, timestamptz, uuid)",
        "resolve_session(text)",
        "revoke_user_session(text)",
    ):
        op.execute(f"ALTER FUNCTION {sig} OWNER TO auth_definer")
        op.execute(f"REVOKE ALL ON FUNCTION {sig} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {sig} TO app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS revoke_user_session(text)")
    op.execute("DROP FUNCTION IF EXISTS resolve_session(text)")
    op.execute("DROP FUNCTION IF EXISTS create_user_session(uuid, uuid, text, timestamptz, uuid)")
    op.execute("DROP FUNCTION IF EXISTS upsert_app_user(uuid, text, text, text)")
    op.execute("DROP FUNCTION IF EXISTS upsert_google_user(uuid, text, text, text)")
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'auth_definer') THEN
                REVOKE ALL PRIVILEGES ON app_user, session FROM auth_definer;
                REVOKE USAGE ON SCHEMA public FROM auth_definer;
                DROP ROLE auth_definer;
            END IF;
        END
        $$;
        """
    )
    op.execute("DROP POLICY IF EXISTS session_self_access ON session")
    op.execute("ALTER TABLE session NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE session DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS app_user_self_select ON app_user")
    op.execute("ALTER TABLE app_user NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE app_user DISABLE ROW LEVEL SECURITY")
    op.drop_index(op.f("ix_session_user_id"), table_name="session")
    op.drop_table("session")
    op.drop_table("app_user")
