"""Base vertical pack definition and registry."""

from dataclasses import dataclass
from typing import Any, Literal

VerticalKind = Literal["ecommerce", "bank", "islamic"]
AgentTone = Literal["friendly", "formal", "concise"]
FactKind = Literal[
    "price", "charge", "hours", "branch", "stock", "product", "policy", "contact", "other"
]

COMMON_HANDOFF_TRIGGERS = (
    "customer_requests_human",
    "customer_frustrated",
    "repeated_unknown_answer",
)
"""Handoff triggers every vertical needs (FR-10.02)."""


@dataclass(frozen=True, slots=True)
class ExpectedFact:
    """A fact most businesses of a vertical have; two values for one key are a conflict."""

    key: str
    kind: FactKind
    name: str
    name_bn: str


@dataclass(frozen=True, slots=True)
class VerticalPack:
    """Mandatory rules, defaults, and readiness gates for a business vertical."""

    vertical: VerticalKind
    requires_reviewer_approval: bool
    restricted_topics: tuple[str, ...]
    handoff_triggers: tuple[str, ...]
    rules: tuple[str, ...]
    default_tone: AgentTone
    default_voice: str
    default_greeting_en: str
    default_greeting_bn: str
    scenario_templates: tuple[str, ...]
    expected_facts: tuple[ExpectedFact, ...]

    def to_snapshot_dict(self) -> dict[str, Any]:
        """Serialize vertical rules for storage inside agent_version.config_snapshot."""
        return {
            "vertical": self.vertical,
            "requires_reviewer_approval": self.requires_reviewer_approval,
            "restricted_topics": list(self.restricted_topics),
            "handoff_triggers": list(self.handoff_triggers),
            "rules": list(self.rules),
        }
