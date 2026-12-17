"""Idempotent demo seed script for local development (shop, bank, Islamic site)."""

import asyncio
import uuid
from dataclasses import dataclass

from sqlalchemy import select

from app.core.db import RlsProbe, tenant_session


@dataclass(frozen=True, slots=True)
class DemoWorkspace:
    """Deterministic demo workspace definition for `make seed`."""

    workspace_id: uuid.UUID
    label: str


DEMO_WORKSPACES: tuple[DemoWorkspace, ...] = (
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000001"),
        label="demo-ecommerce-shop",
    ),
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000002"),
        label="demo-bank",
    ),
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000003"),
        label="demo-islamic-site",
    ),
)


async def seed_demo_workspaces() -> int:
    """Insert missing demo workspace probes idempotently; returns count of newly added rows."""
    inserted = 0
    for demo in DEMO_WORKSPACES:
        async with tenant_session(demo.workspace_id) as session:
            existing = await session.scalar(
                select(RlsProbe).where(RlsProbe.label == demo.label),
            )
            if existing is None:
                session.add(RlsProbe(workspace_id=demo.workspace_id, label=demo.label))
                inserted += 1
    return inserted


def main() -> None:
    """CLI entrypoint for `make seed`."""
    count = asyncio.run(seed_demo_workspaces())
    print(f"Seeded {count} new demo workspace(s) (total: {len(DEMO_WORKSPACES)}).")


if __name__ == "__main__":
    main()
