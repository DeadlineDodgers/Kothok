"""Agent versions, publish and restore, and the shared audit log (F5-2)."""

import uuid
from typing import Any, Literal, cast

from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import tenant_session, uuid7
from app.core.errors import ConflictError, NotFoundError
from app.modules.agents.models import AgentVersion, AuditLog
from app.modules.agents.schemas import (
    AgentGenerateRequest,
    AgentLanguage,
    AgentVersionCreate,
    AgentVersionListResponse,
    AgentVersionRead,
    AuditLogListResponse,
    AuditLogRead,
    LiveAgentPolicy,
    VerticalPackRead,
)
from app.modules.auth.schemas import WorkspaceUser
from app.modules.workspaces.schemas import WorkspaceRead
from app.modules.workspaces.service import get_workspace
from app.verticals import get_vertical_pack as load_vertical_pack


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


async def live_knowledge_release(workspace_id: uuid.UUID) -> int:
    """Return the live version's knowledge release, or the current one if none is live yet."""
    async with tenant_session(workspace_id) as session:
        release = await session.scalar(
            select(AgentVersion.knowledge_release).where(
                AgentVersion.workspace_id == workspace_id, AgentVersion.status == "live"
            )
        )
    return current_knowledge_release(workspace_id) if release is None else release


def _policy_from_snapshot(
    vertical: str,
    snapshot: dict[str, Any] | None,
    *,
    knowledge_release: int,
) -> LiveAgentPolicy:
    """Resolve vertical rules from a version snapshot, falling back to the current pack."""
    pack = load_vertical_pack(vertical)
    raw_rules = snapshot.get("rules") if isinstance(snapshot, dict) else None
    raw_restricted = snapshot.get("restricted_topics") if isinstance(snapshot, dict) else None
    raw_handoff = snapshot.get("handoff_triggers") if isinstance(snapshot, dict) else None
    return LiveAgentPolicy(
        knowledge_release=knowledge_release,
        vertical=pack.vertical,
        rules=tuple(str(r) for r in raw_rules) if raw_rules else pack.rules,
        restricted_topics=(
            tuple(str(t) for t in raw_restricted) if raw_restricted else pack.restricted_topics
        ),
        handoff_triggers=(
            tuple(str(t) for t in raw_handoff) if raw_handoff else pack.handoff_triggers
        ),
    )


async def live_agent_policy(workspace_id: uuid.UUID) -> LiveAgentPolicy:
    """Return the live version's rules and knowledge release, or current pack if none is live."""
    async with tenant_session(workspace_id) as session:
        row = await session.scalar(
            select(AgentVersion).where(
                AgentVersion.workspace_id == workspace_id, AgentVersion.status == "live"
            )
        )
    if row is not None:
        return _policy_from_snapshot(
            row.vertical,
            row.config_snapshot,
            knowledge_release=row.knowledge_release,
        )
    workspace = await get_workspace(workspace_id)
    return _policy_from_snapshot(
        workspace.vertical,
        None,
        knowledge_release=current_knowledge_release(workspace_id),
    )


async def generate_version(actor: WorkspaceUser, body: AgentGenerateRequest) -> AgentVersionRead:
    """Save a first draft from the workspace's vertical pack defaults and languages."""
    # TODO(#84): incorporate workspace approved facts once F3 lands (FR-5.01).
    workspace = await get_workspace(actor.workspace_id)
    pack = load_vertical_pack(workspace.vertical)
    return await _save_draft(
        actor,
        workspace,
        AgentVersionCreate(
            name=body.name or f"{workspace.name[:100]} Assistant",
            tone=pack.default_tone,
            voice=pack.default_voice,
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
        pack = load_vertical_pack(workspace.vertical)
        row = AgentVersion(
            id=uuid7(),
            workspace_id=workspace.id,
            version_number=(latest or 0) + 1,
            vertical=workspace.vertical,
            **settings,
            knowledge_release=release,
            config_snapshot={**settings, **pack.to_snapshot_dict()},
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


async def publish_version(actor: WorkspaceUser, version_id: uuid.UUID) -> AgentVersionRead:
    """Make a ready version live and retire the one it replaces."""
    return await _make_live(
        actor, version_id, from_status="ready", action="agent_version.published"
    )


async def restore_version(actor: WorkspaceUser, version_id: uuid.UUID) -> AgentVersionRead:
    """Make a retired version live again with its own knowledge release (ADR-0026)."""
    return await _make_live(
        actor, version_id, from_status="retired", action="agent_version.restored"
    )


async def _make_live(
    actor: WorkspaceUser,
    version_id: uuid.UUID,
    *,
    from_status: Literal["ready", "retired"],
    action: str,
) -> AgentVersionRead:
    """Swap the live version and write the audit entry in one transaction."""
    in_workspace = AgentVersion.workspace_id == actor.workspace_id
    try:
        async with tenant_session(actor.workspace_id) as session:
            target = await session.scalar(
                select(AgentVersion).where(in_workspace, AgentVersion.id == version_id)
            )
            if target is None:
                raise NotFoundError("Agent version not found")
            pack = load_vertical_pack(target.vertical)
            if pack.requires_reviewer_approval and target.reviewer_approved_at is None:
                raise ConflictError(
                    "A reviewer must approve this version first",
                    code="reviewer_approval_required",
                )

            replaced_number = await session.scalar(
                update(AgentVersion)
                .where(in_workspace, AgentVersion.status == "live", AgentVersion.id != version_id)
                .values(status="retired")
                .returning(AgentVersion.version_number)
            )
            # Check the status again while updating, in case another request just changed it.
            row = await session.scalar(
                update(AgentVersion)
                .where(
                    in_workspace,
                    AgentVersion.id == version_id,
                    AgentVersion.status == from_status,
                )
                .values(status="live")
                .returning(AgentVersion)
                .execution_options(populate_existing=True)
            )
            if row is None:
                raise ConflictError(
                    f"Only a {from_status} version can be made live this way",
                    code=f"version_not_{from_status}",
                )
            await record_audit_event(
                session,
                workspace_id=actor.workspace_id,
                actor_id=actor.user_id,
                actor_role=actor.role,
                action=action,
                entity_type="agent_version",
                entity_id=row.id,
                details={
                    "version_number": row.version_number,
                    "replaced_version_number": replaced_number,
                },
            )
            return _to_read(row)
    except IntegrityError as exc:
        if "uq_agent_version_ws_live" not in str(exc.orig):
            raise
        raise ConflictError(
            "Another version was made live at the same time, please check and try again",
            code="live_version_changed",
        ) from exc


async def get_vertical_pack(workspace_id: uuid.UUID) -> VerticalPackRead:
    """Return the vertical pack rules for the current workspace."""
    workspace = await get_workspace(workspace_id)
    pack = load_vertical_pack(workspace.vertical)
    return VerticalPackRead(
        vertical=pack.vertical,
        requires_reviewer_approval=pack.requires_reviewer_approval,
        restricted_topics=list(pack.restricted_topics),
        handoff_triggers=list(pack.handoff_triggers),
        default_tone=pack.default_tone,
        default_greeting_en=pack.default_greeting_en,
        default_greeting_bn=pack.default_greeting_bn,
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
