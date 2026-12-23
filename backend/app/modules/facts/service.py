"""Facts, source text approval, and knowledge releases; example data until F3-2 to F3-6."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from app.core.db import uuid7
from app.core.errors import AppError, ConflictError, NotFoundError
from app.modules.auth.schemas import WorkspaceUser
from app.modules.facts import example_data
from app.modules.facts.schemas import (
    FactApprove,
    FactHistoryEntry,
    FactHistoryResponse,
    FactListResponse,
    FactRead,
    FactUpdate,
    KnowledgeReleaseRead,
    MissingFactListResponse,
    ReleaseCreate,
    ReleasedFact,
    ReleasePreview,
    ReviewStatus,
    SourceTextRead,
)
from app.verticals import FactKind


def _find_fact(fact_id: uuid.UUID) -> FactRead:
    for fact in example_data.FACTS:
        if fact.id == fact_id:
            return fact
    raise NotFoundError("Fact not found")


AMOUNT_FIELDS = ("value", "value_bn", "price_bdt")
"""Fields that say the same thing, so one edit must cover all of them."""


def _check_amount_fields(fact: FactRead, changes: dict[str, object]) -> None:
    """Refuse an edit that would leave an old price in another field."""
    if not any(field in changes for field in AMOUNT_FIELDS):
        return
    missing = [
        field
        for field in AMOUNT_FIELDS
        if field not in changes and getattr(fact, field) is not None
    ]
    if missing:
        raise AppError(
            "Send the value, the Bangla value, and the price together",
            code="amount_fields_required",
            status_code=422,
            details={"missing": missing},
        )


def _find_source_text(source_id: uuid.UUID) -> SourceTextRead:
    for source in example_data.SOURCE_TEXTS:
        if source.source_id == source_id:
            return source
    raise NotFoundError("Source not found")


async def list_facts(
    workspace_id: uuid.UUID,
    *,
    status: ReviewStatus | None = None,
    source_id: uuid.UUID | None = None,
    conflicts_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> FactListResponse:
    """List facts, with rows of the same key and value shown as one fact."""
    # TODO(#91): F3-2 reads extracted_fact inside tenant_session; F3-3 adds conflicts.
    _ = workspace_id
    facts = [
        fact
        for fact in example_data.FACTS
        if (status is None or fact.review_status == status)
        and (source_id is None or any(s.source_id == source_id for s in fact.sources))
        and (not conflicts_only or fact.conflicts_with)
    ]
    return FactListResponse(items=facts[offset : offset + limit], total=len(facts))


async def list_missing_facts(workspace_id: uuid.UUID) -> MissingFactListResponse:
    """List facts the vertical expects but no source contains (FR-3.03)."""
    # TODO(#91): F3-3 compares the vertical's expected facts with the found facts.
    _ = workspace_id
    return MissingFactListResponse(items=list(example_data.MISSING_FACTS))


async def update_fact(actor: WorkspaceUser, fact_id: uuid.UUID, body: FactUpdate) -> FactRead:
    """Change a fact; it must be approved again before it is used."""
    # TODO(#91): F3-4 saves the edit, or a replacement row if the fact is in a release.
    _ = actor
    fact = _find_fact(fact_id)
    changes = body.model_dump(exclude_unset=True)
    _check_amount_fields(fact, changes)
    pending: dict[str, object] = {
        "review_status": "pending",
        "reviewed_by": None,
        "reviewed_at": None,
    }
    if fact.in_use:
        # Customers keep the released fact until the next release swaps them (design §6.4).
        pending |= {"id": uuid7(), "in_use": False, "replaces_id": fact.id}
    return fact.model_copy(update={**changes, **pending})


async def approve_fact(actor: WorkspaceUser, fact_id: uuid.UUID, body: FactApprove) -> FactRead:
    """Approve a fact; a conflict needs `replace_others` (FR-3.05)."""
    # TODO(#91): F3-4 saves the decision and its audit entry in one transaction.
    fact = _find_fact(fact_id)
    if fact.conflicts_with and not body.replace_others:
        raise ConflictError("Another source has a different value", code="fact_conflict")
    return fact.model_copy(
        update={"review_status": "approved", "conflicts_with": [], **_reviewed(actor)}
    )


async def reject_fact(actor: WorkspaceUser, fact_id: uuid.UUID) -> FactRead:
    """Reject a fact, or let a released one leave with the next release (design §6.4)."""
    # TODO(#91): F3-4 saves the decision and its audit entry in one transaction.
    fact = _find_fact(fact_id)
    decision = {"leaves_next_release": True} if fact.in_use else {"review_status": "rejected"}
    return fact.model_copy(update={**decision, "conflicts_with": [], **_reviewed(actor)})


def _reviewed(actor: WorkspaceUser) -> dict[str, object]:
    return {"reviewed_by": actor.user_id, "reviewed_at": datetime.now(UTC)}


async def fact_history(actor: WorkspaceUser, fact_id: uuid.UUID) -> FactHistoryResponse:
    """List who decided what about a fact, newest first (FR-3.07)."""
    # TODO(#91): F3-4 reads the shared audit log.
    _find_fact(fact_id)
    entry = FactHistoryEntry(
        action="fact.edited",
        actor_id=actor.user_id,
        actor_role="owner",
        details={"old_value": "70 BDT", "new_value": "60 BDT"},
        created_at=datetime(2026, 12, 23, tzinfo=UTC),
    )
    return FactHistoryResponse(items=[entry])


async def get_source_text(workspace_id: uuid.UUID, source_id: uuid.UUID) -> SourceTextRead:
    """Return the text of a source with its held-back and unchecked parts."""
    # TODO(#91): F3-4 reads the pages and text parts through the sources service.
    _ = workspace_id
    return _find_source_text(source_id)


async def approve_source_text(actor: WorkspaceUser, source_id: uuid.UUID) -> SourceTextRead:
    """Approve the text of a source as a whole (FR-3.08)."""
    # TODO(#91): F3-4 saves the decision, and answers 409 while facts are still being found.
    _ = actor
    return _find_source_text(source_id).model_copy(update={"review_status": "approved"})


async def reject_source_text(actor: WorkspaceUser, source_id: uuid.UUID) -> SourceTextRead:
    """Reject the text of a source, or let released text leave with the next release."""
    # TODO(#91): F3-4 saves the decision and its audit entry in one transaction.
    _ = actor
    source = _find_source_text(source_id)
    decision = {"leaves_next_release": True} if source.in_use else {"review_status": "rejected"}
    return source.model_copy(update=decision)


async def start_extraction(workspace_id: uuid.UUID, source_id: uuid.UUID) -> SourceTextRead:
    """Look for facts again in the parts that could not be checked."""
    # TODO(#91): F3-2 puts extract_facts_job on the extract queue.
    _ = workspace_id
    return _find_source_text(source_id).model_copy(update={"facts_status": "processing"})


async def preview_release(workspace_id: uuid.UUID) -> ReleasePreview:
    """Show what "Update knowledge" would add, remove, and hold back."""
    # TODO(#91): F3-6 works this out from the facts and text parts.
    _ = workspace_id
    return example_data.RELEASE_PREVIEW


async def create_release(actor: WorkspaceUser, body: ReleaseCreate) -> KnowledgeReleaseRead:
    """Make the next knowledge release and a draft agent version that uses it (FR-5.07)."""
    # TODO(#91): F3-6 saves the release, the draft version, and the audit entry together.
    _ = body
    return KnowledgeReleaseRead(
        id=uuid7(),
        number=example_data.RELEASE_PREVIEW.next_number,
        created_by=actor.user_id,
        created_at=datetime.now(UTC),
    )


async def list_released_facts(
    workspace_id: uuid.UUID, release: int, kinds: Sequence[FactKind]
) -> list[ReleasedFact]:
    """Return the approved facts of one release, for the fact lookup in F4."""
    # TODO(#91): F3-4 adds the query. Empty until then, so customers never hear example data.
    _ = (workspace_id, release, kinds)
    return []
