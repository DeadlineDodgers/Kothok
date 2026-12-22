"""Agent versions and the shared audit log (F5-2); publish and restore are still stubs."""

import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import tenant_session, uuid7
from app.core.errors import NotFoundError
from app.modules.agents.models import AgentVersion, AuditLog
from app.modules.agents.schemas import (
    AgentGenerateRequest,
    AgentLanguage,
    AgentVersionCreate,
    AgentVersionListResponse,
    AgentVersionRead,
    AgentVersionStatus,
    AuditLogListResponse,
    AuditLogRead,
    VerticalPackRead,
)
from app.modules.auth.schemas import WorkspaceUser
from app.modules.workspaces.schemas import WorkspaceRead
from app.modules.workspaces.service import get_workspace

DEFAULT_VOICE = "bn-BD-default"

_STUB_VERSION_ID = uuid.UUID("0193f500-0000-7000-8000-000000000001")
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


def _to_read(row: AgentVersion) -> AgentVersionRead:
    return AgentVersionRead.model_validate(row, from_attributes=True)


async def list_versions(workspace_id: uuid.UUID) -> AgentVersionListResponse:
    """List the workspace's agent versions, newest first."""
    async with tenant_session(workspace_id) as session:
        rows = await session.scalars(
            select(AgentVersion)
            .where(AgentVersion.workspace_id == workspace_id)
            .order_by(AgentVersion.version_number.desc())
        )
        return AgentVersionListResponse(items=[_to_read(row) for row in rows])


async def get_version(workspace_id: uuid.UUID, version_id: uuid.UUID) -> AgentVersionRead:
    """Return a single agent version by ID."""
    async with tenant_session(workspace_id) as session:
        row = await session.scalar(
            select(AgentVersion).where(
                AgentVersion.workspace_id == workspace_id, AgentVersion.id == version_id
            )
        )
        if row is None:
            raise NotFoundError("Agent version not found")
        return _to_read(row)


def current_knowledge_release(workspace_id: uuid.UUID) -> int:
    """Return the latest knowledge release number for the workspace."""
    # TODO(#44): read the workspace's current knowledge release once F3-6 lands.
    _ = workspace_id
    return 1


async def generate_version(actor: WorkspaceUser, body: AgentGenerateRequest) -> AgentVersionRead:
    """Save a first draft from the workspace's languages and default greeting."""
    # TODO(#45): take the defaults from the real vertical pack and approved facts (FR-5.01).
    workspace = await get_workspace(actor.workspace_id)
    pack = await get_vertical_pack(actor.workspace_id)
    return await _save_draft(
        actor,
        workspace,
        AgentVersionCreate(
            name=body.name or f"{workspace.name[:100]} Assistant",
            tone=pack.default_tone,
            voice=DEFAULT_VOICE,
            greeting=(
                pack.default_greeting_bn
                if "bn" in workspace.languages
                else pack.default_greeting_en
            ),
            languages=cast(list[AgentLanguage], workspace.languages),
        ),
    )


async def create_version(actor: WorkspaceUser, body: AgentVersionCreate) -> AgentVersionRead:
    """Save an edited configuration as a new draft; older versions never change (FR-5.04)."""
    return await _save_draft(actor, await get_workspace(actor.workspace_id), body)


async def _save_draft(
    actor: WorkspaceUser, workspace: WorkspaceRead, config: AgentVersionCreate
) -> AgentVersionRead:
    """Insert the next version and its audit entry in one transaction."""
    release = current_knowledge_release(workspace.id)
    async with tenant_session(workspace.id) as session:
        # Saves in one workspace take turns, so two at once get different numbers.
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"agent_version:{workspace.id}"},
        )
        latest = await session.scalar(
            select(func.max(AgentVersion.version_number)).where(
                AgentVersion.workspace_id == workspace.id
            )
        )
        settings = config.model_dump(mode="json")
        row = AgentVersion(
            id=uuid7(),
            workspace_id=workspace.id,
            version_number=(latest or 0) + 1,
            vertical=workspace.vertical,
            **settings,
            knowledge_release=release,
            # TODO(#45): add the vertical pack's rules to the snapshot (FR-5.06).
            config_snapshot={"vertical": workspace.vertical, **settings},
            status="draft",
            created_by=actor.user_id,
        )
        session.add(row)
        await session.flush()
        await session.refresh(row)
        await record_audit_event(
            session,
            workspace_id=workspace.id,
            actor_id=actor.user_id,
            actor_role=actor.role,
            action="agent_version.created",
            entity_type="agent_version",
            entity_id=row.id,
            details={"version_number": row.version_number, "knowledge_release": release},
        )
        return _to_read(row)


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
    """List the workspace's audit log entries, newest first."""
    query = select(AuditLog).where(AuditLog.workspace_id == workspace_id)
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)
    async with tenant_session(workspace_id) as session:
        rows = await session.scalars(
            query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
        )
        return AuditLogListResponse(
            items=[AuditLogRead.model_validate(row, from_attributes=True) for row in rows]
        )


async def record_audit_event(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    """Add an audit entry in the caller's transaction, so change and entry save together."""
    session.add(
        AuditLog(
            id=uuid7(),
            workspace_id=workspace_id,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
    )
    await session.flush()
