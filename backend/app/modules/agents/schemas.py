"""Pydantic v2 contracts for agent versions, vertical packs, and audit logs (F5-1)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.modules.agents.disclosure import discloses_virtual_assistant
from app.verticals import AgentTone, VerticalKind

AgentLanguage = Literal["bn", "en", "mixed"]
AgentVersionStatus = Literal["draft", "not_ready", "needs_fixes", "ready", "live", "retired"]


class AgentGenerateRequest(BaseModel):
    """Request body to generate an initial agent config from vertical defaults."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)


class AgentVersionCreate(BaseModel):
    """Request body to create a new immutable agent version."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    tone: AgentTone
    voice: str = Field(min_length=1, max_length=80)
    greeting: str = Field(min_length=1, max_length=500)
    languages: list[AgentLanguage] = Field(min_length=1)

    @field_validator("greeting")
    @classmethod
    def _greeting_discloses_ai(cls, value: str) -> str:
        if not discloses_virtual_assistant(value):
            # PydanticCustomError, because a ValueError is not JSON-serializable in error details.
            raise PydanticCustomError(
                "ai_disclosure_missing",
                "Greeting must say that the customer is talking to a virtual assistant",
            )
        return value


class AgentVersionRead(BaseModel):
    """Public representation of an immutable agent version."""

    id: uuid.UUID
    workspace_id: uuid.UUID
    version_number: int
    vertical: VerticalKind
    name: str
    tone: AgentTone
    voice: str
    greeting: str
    languages: list[AgentLanguage]
    knowledge_release: int
    config_snapshot: dict[str, Any]
    status: AgentVersionStatus
    reviewer_approved_by: uuid.UUID | None = None
    reviewer_approved_at: datetime | None = None
    created_by: uuid.UUID
    created_at: datetime


class AgentVersionListResponse(BaseModel):
    """List wrapper for workspace agent versions."""

    items: list[AgentVersionRead]


class VerticalPackRead(BaseModel):
    """Vertical pack rules, restricted topics, and gates applied to a workspace."""

    vertical: VerticalKind
    requires_reviewer_approval: bool
    restricted_topics: list[str]
    handoff_triggers: list[str]
    default_tone: AgentTone
    default_greeting_en: str
    default_greeting_bn: str


class LiveAgentPolicy(BaseModel):
    """Runtime vertical rules and knowledge release for answering a workspace's questions."""

    knowledge_release: int
    vertical: VerticalKind
    rules: tuple[str, ...]
    restricted_topics: tuple[str, ...]
    handoff_triggers: tuple[str, ...]


class AuditLogRead(BaseModel):
    """Immutable audit log entry (NFR-S-06)."""

    id: uuid.UUID
    workspace_id: uuid.UUID
    actor_id: uuid.UUID
    actor_role: str
    action: str
    entity_type: str
    entity_id: uuid.UUID
    details: dict[str, Any]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """List wrapper for workspace audit log entries."""

    items: list[AuditLogRead]
