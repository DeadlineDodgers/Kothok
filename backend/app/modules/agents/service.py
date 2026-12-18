"""Stub service returning fixed example data for the F5-1 contract."""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.modules.agents.schemas import (
    AgentGenerateRequest,
    AgentVersionCreate,
    AgentVersionListResponse,
    AgentVersionRead,
    AgentVersionStatus,
    AuditLogListResponse,
    AuditLogRead,
    VerticalPackRead,
)

_STUB_VERSION_ID = uuid.UUID("0193f500-0000-7000-8000-000000000001")
_STUB_AUDIT_ID = uuid.UUID("0193f500-0000-7000-8000-000000000002")
_STUB_USER_ID = uuid.UUID("0193f500-0000-7000-8000-000000000003")
_STUB_TIME = datetime(2026, 12, 18, 0, 0, 0, tzinfo=UTC)


def _example_version(
    workspace_id: uuid.UUID,
    *,
    version_id: uuid.UUID = _STUB_VERSION_ID,
    version_number: int = 1,
    name: str = "Kothok Shop Assistant",
    knowledge_release: int = 1,
    status: AgentVersionStatus = "draft",
) -> AgentVersionRead:
    return AgentVersionRead(
        id=version_id,
        workspace_id=workspace_id,
        version_number=version_number,
        vertical="ecommerce",
        name=name,
        tone="friendly",
        voice="bn-BD-default",
        greeting="Assalamu Alaikum! I am Kothok, an AI virtual assistant. How can I help?",
        languages=["bn", "en"],
        knowledge_release=knowledge_release,
        config_snapshot={"vertical": "ecommerce", "disclosure_required": True},
        status=status,
        created_by=_STUB_USER_ID,
        created_at=_STUB_TIME,
    )


async def list_versions(workspace_id: uuid.UUID) -> AgentVersionListResponse:
    """List immutable agent versions in the current workspace."""
    # TODO(#44): query agent_version rows inside tenant_session(workspace_id).
    return AgentVersionListResponse(items=[_example_version(workspace_id)])


async def get_version(workspace_id: uuid.UUID, version_id: uuid.UUID) -> AgentVersionRead:
    """Return a single agent version by ID."""
    # TODO(#44): fetch agent_version inside tenant_session(workspace_id) or raise NotFoundError.
    return _example_version(workspace_id, version_id=version_id)


def current_knowledge_release(workspace_id: uuid.UUID) -> int:
    """Return the latest knowledge release number for the workspace."""
    # TODO(#44): read the workspace's current knowledge release once F3-6 lands.
    _ = workspace_id
    return 1


async def generate_version(
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    body: AgentGenerateRequest,
) -> AgentVersionRead:
    """Generate an initial agent version from vertical defaults."""
    # TODO(#44): load workspace vertical, build config_snapshot, save draft, and write audit_log.
    _ = actor_id
    return _example_version(
        workspace_id,
        name=body.name or "Kothok Shop Assistant",
        knowledge_release=current_knowledge_release(workspace_id),
    )


async def create_version(
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    body: AgentVersionCreate,
) -> AgentVersionRead:
    """Validate and save a new immutable agent version."""
    # TODO(#44): validate AI disclosure + vertical rules, insert new version, write audit_log.
    return AgentVersionRead(
        id=_STUB_VERSION_ID,
        workspace_id=workspace_id,
        version_number=2,
        vertical="ecommerce",
        name=body.name,
        tone=body.tone,
        voice=body.voice,
        greeting=body.greeting,
        languages=body.languages,
        knowledge_release=current_knowledge_release(workspace_id),
        config_snapshot={"vertical": "ecommerce", "tone": body.tone},
        status="draft",
        created_by=actor_id,
        created_at=_STUB_TIME,
    )


async def restore_version(
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    version_id: uuid.UUID,
) -> AgentVersionRead:
    """Make a retired version live again and retire the current live version."""
    # TODO(#44): swap retired -> live (no new row), retire old live, and write audit_log.
    _ = actor_id
    return _example_version(workspace_id, version_id=version_id, status="live")


async def publish_version(
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    version_id: uuid.UUID,
) -> AgentVersionRead:
    """Publish a ready version to live (enforcing reviewer gate for bank/islamic)."""
    # TODO(#44): verify status == 'ready' and reviewer approval, set live, write audit_log.
    _ = actor_id
    return _example_version(workspace_id, version_id=version_id, status="live")


async def get_vertical_pack(workspace_id: uuid.UUID) -> VerticalPackRead:
    """Return the vertical pack rules for the current workspace."""
    # TODO(#45): load real vertical pack from app/verticals/ based on workspace.vertical.
    _ = workspace_id
    return VerticalPackRead(
        vertical="ecommerce",
        requires_reviewer_approval=False,
        restricted_topics=["unverified_price", "unverified_discount"],
        handoff_triggers=["payment_dispute", "damaged_goods"],
        default_tone="friendly",
        default_greeting_en="Hello! I am an AI virtual assistant. How can I help you today?",
        default_greeting_bn="হ্যালো! আমি একটি এআই ভার্চুয়াল অ্যাসিস্ট্যান্ট। কীভাবে সাহায্য করতে পারি?",
    )


async def list_audit_logs(
    workspace_id: uuid.UUID,
    *,
    entity_type: str | None = None,
    limit: int = 50,
) -> AuditLogListResponse:
    """List immutable audit log entries for the current workspace."""
    # TODO(#44): query audit_log rows inside tenant_session(workspace_id).
    _ = (entity_type, limit)
    return AuditLogListResponse(
        items=[
            AuditLogRead(
                id=_STUB_AUDIT_ID,
                workspace_id=workspace_id,
                actor_id=_STUB_USER_ID,
                actor_role="owner",
                action="agent_version.created",
                entity_type="agent_version",
                entity_id=_STUB_VERSION_ID,
                details={"version_number": 1},
                created_at=_STUB_TIME,
            )
        ]
    )


async def record_audit_event(
    *,
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    """Shared helper to append an audit_log entry inside the active tenant session."""
    # TODO(#44): persist AuditLog row inside tenant_session(workspace_id).
    _ = (workspace_id, actor_id, actor_role, action, entity_type, entity_id, details)
