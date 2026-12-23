"""Idempotent demo seed script for local development (shop, bank, Islamic site)."""

import asyncio
import uuid
from dataclasses import dataclass

from sqlalchemy import select, text

from app.core.db import RlsProbe, get_session_factory, tenant_session, uuid7
from app.modules.workspaces.models import Workspace

DEMO_OWNER_EMAIL = "owner@demo.local"
DEMO_OWNER_ID = uuid.uuid5(uuid.NAMESPACE_DNS, f"dev:{DEMO_OWNER_EMAIL}")


@dataclass(frozen=True, slots=True)
class DemoWorkspace:
    """Deterministic demo workspace definition for `make seed`."""

    workspace_id: uuid.UUID
    label: str
    name: str
    website_url: str
    vertical: str
    languages: tuple[str, ...] = ("bn", "en")


DEMO_WORKSPACES: tuple[DemoWorkspace, ...] = (
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000001"),
        label="demo-ecommerce-shop",
        name="Demo E-Commerce Shop",
        website_url="https://demo-shop.kothok.local",
        vertical="ecommerce",
    ),
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000002"),
        label="demo-bank",
        name="Demo Bank",
        website_url="https://demo-bank.kothok.local",
        vertical="bank",
    ),
    DemoWorkspace(
        workspace_id=uuid.UUID("0193a000-0000-7000-8000-000000000003"),
        label="demo-islamic-site",
        name="Demo Islamic Site",
        website_url="https://demo-islamic.kothok.local",
        vertical="islamic",
    ),
)


async def seed_demo_workspaces() -> int:
    """Insert missing demo workspaces and RLS probes idempotently; returns new count."""
    factory = get_session_factory()
    async with factory() as session, session.begin():
        await session.execute(
            text("SELECT upsert_app_user(:uid, :sub, :email, :name)"),
            {
                "uid": DEMO_OWNER_ID,
                "sub": f"dev:{DEMO_OWNER_EMAIL}",
                "email": DEMO_OWNER_EMAIL,
                "name": "Demo Owner",
            },
        )

    inserted = 0
    for demo in DEMO_WORKSPACES:
        async with tenant_session(demo.workspace_id) as session:
            existing_ws = await session.scalar(
                select(Workspace).where(Workspace.id == demo.workspace_id),
            )
        if existing_ws is None:
            async with factory() as session, session.begin():
                await session.execute(
                    text(
                        "SELECT create_workspace_for_user("
                        ":wid, :mid, :uid, :name, :url, :vertical, :langs, :tz)"
                    ),
                    {
                        "wid": demo.workspace_id,
                        "mid": uuid7(),
                        "uid": DEMO_OWNER_ID,
                        "name": demo.name,
                        "url": demo.website_url,
                        "vertical": demo.vertical,
                        "langs": list(demo.languages),
                        "tz": "Asia/Dhaka",
                    },
                )
            inserted += 1

        async with tenant_session(demo.workspace_id) as session:
            existing = await session.scalar(
                select(RlsProbe).where(RlsProbe.label == demo.label),
            )
            if existing is None:
                session.add(RlsProbe(workspace_id=demo.workspace_id, label=demo.label))
                if existing_ws is not None:
                    inserted += 1
    return inserted


def main() -> None:
    """CLI entrypoint for `make seed`."""
    count = asyncio.run(seed_demo_workspaces())
    print(f"Seeded {count} new demo workspace(s) (total: {len(DEMO_WORKSPACES)}).")


if __name__ == "__main__":
    main()
