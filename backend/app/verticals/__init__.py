"""Vertical pack registry for ecommerce, bank, and islamic workspaces."""

from app.verticals.bank import BANK_PACK
from app.verticals.base import AgentTone, ExpectedFact, FactKind, VerticalKind, VerticalPack
from app.verticals.ecommerce import ECOMMERCE_PACK
from app.verticals.islamic import ISLAMIC_PACK

VERTICAL_PACKS: dict[VerticalKind, VerticalPack] = {
    "ecommerce": ECOMMERCE_PACK,
    "bank": BANK_PACK,
    "islamic": ISLAMIC_PACK,
}


def get_vertical_pack(vertical: str) -> VerticalPack:
    """Return the VerticalPack for a workspace vertical, raising ValueError if unknown."""
    if vertical not in VERTICAL_PACKS:
        raise ValueError(f"Unknown vertical: {vertical}")
    return VERTICAL_PACKS[vertical]


__all__ = [
    "BANK_PACK",
    "ECOMMERCE_PACK",
    "ISLAMIC_PACK",
    "VERTICAL_PACKS",
    "AgentTone",
    "ExpectedFact",
    "FactKind",
    "VerticalKind",
    "VerticalPack",
    "get_vertical_pack",
]
