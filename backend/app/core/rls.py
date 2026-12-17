"""PostgreSQL Row-Level Security (RLS) SQL helpers for Alembic migrations (ADR-0007)."""


def enable_rls_sql(table_name: str) -> list[str]:
    """Return SQL statements to enable and force workspace_id RLS on a table."""
    policy_name = f"{table_name}_workspace_isolation"
    expr = "workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
    return [
        f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY",
        f"CREATE POLICY {policy_name} ON {table_name} USING ({expr}) WITH CHECK ({expr})",
    ]


def disable_rls_sql(table_name: str) -> list[str]:
    """Return SQL statements to drop the workspace_id RLS policy and disable RLS."""
    policy_name = f"{table_name}_workspace_isolation"
    return [
        f"DROP POLICY IF EXISTS {policy_name} ON {table_name}",
        f"ALTER TABLE {table_name} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY",
    ]
