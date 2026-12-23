"""Async Alembic environment configured to use DATABASE_ADMIN_URL."""

import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.db import Base
from app.modules.agents import models as _agent_models  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401
from app.modules.facts import models as _facts_models  # noqa: F401
from app.modules.sources import models as _source_models  # noqa: F401
from app.modules.workspaces import models as _workspace_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_admin_database_url() -> str:
    """Return the admin migration URL; never fall back to the app role."""
    url = os.environ.get("DATABASE_ADMIN_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_ADMIN_URL is required for migrations (ADR-0007: "
            "migrations must run as the admin role, not the app role)."
        )
    return url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (SQL output without a live DB connection)."""
    context.configure(
        url=get_admin_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Execute migrations against an open database connection."""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine with NullPool and apply pending migrations."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_admin_database_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
