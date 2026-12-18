"""Async SQLAlchemy engine, base models, UUIDv7 helper, and tenant_session (ADR-0007)."""

import os
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, MetaData, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def uuid7() -> uuid.UUID:
    """Generate a time-sortable RFC 9562 UUIDv7."""
    ms = time.time_ns() // 1_000_000
    rand = bytearray(os.urandom(10))
    ts_bytes = ms.to_bytes(6, "big")
    rand[0] = (rand[0] & 0x0F) | 0x70  # version 7
    rand[2] = (rand[2] & 0x3F) | 0x80  # RFC 4122/9562 variant
    return uuid.UUID(bytes=bytes(ts_bytes) + bytes(rand))


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class TenantMixin:
    """Standard columns for every tenant-scoped business table."""

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class RlsProbe(TenantMixin, Base):
    """Minimal tenant-scoped table used to verify Alembic + PostgreSQL RLS isolation."""

    __tablename__ = "rls_probes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid7,
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False)


def create_engine(database_url: str) -> AsyncEngine:
    """Create an async SQLAlchemy engine."""
    return create_async_engine(database_url, pool_pre_ping=True)


@lru_cache
def get_engine() -> AsyncEngine:
    """Return the cached async engine for the app role."""
    return create_engine(get_settings().database_url)


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the cached async session factory."""
    return async_sessionmaker(get_engine(), expire_on_commit=False)


@asynccontextmanager
async def tenant_session(
    workspace_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncIterator[AsyncSession]:
    """Open a transaction scoped to a single workspace via SET LOCAL app.workspace_id."""
    factory = session_factory or get_session_factory()
    async with factory() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.workspace_id', :wid, true)"),
            {"wid": str(workspace_id)},
        )
        yield session


@asynccontextmanager
async def user_session(
    user_id: uuid.UUID,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> AsyncIterator[AsyncSession]:
    """Open a transaction scoped to app.user_id for pre-workspace lookups (ADR-0007)."""
    factory = session_factory or get_session_factory()
    async with factory() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.user_id', :uid, true)"),
            {"uid": str(user_id)},
        )
        yield session
