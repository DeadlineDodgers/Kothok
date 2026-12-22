"""Unit tests for wiring vertical pack rules into the Answer Engine (F5, FR-5.06, #84)."""

import uuid
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.core.db import uuid7
from app.modules.agents import service as agents_service
from app.modules.agents.schemas import LiveAgentPolicy
from app.modules.agents.service import _policy_from_snapshot, live_agent_policy
from app.modules.answer_engine.engine import GroundedAnswerEngine
from app.modules.answer_engine.interface import AnswerRequest
from app.modules.answer_engine.retrieval import RetrievedChunk
from app.providers.base import ChatMessage, TokenChunk
from app.providers.fakes import FakeEmbedder, FakeLLM
from app.verticals import get_vertical_pack


class _StaticRetriever:
    def __init__(self, chunks: Sequence[RetrievedChunk]) -> None:
        self._chunks = list(chunks)

    async def retrieve(
        self,
        workspace_id: uuid.UUID,
        query_text: str,
        query_embedding: Sequence[float],
        release_version: int,
    ) -> list[RetrievedChunk]:
        _ = (workspace_id, query_text, query_embedding, release_version)
        return list(self._chunks)


class _RecordingLLM(FakeLLM):
    def __init__(self) -> None:
        super().__init__(response_text="Verified answer.")
        self.seen_system_prompts: list[str] = []

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        max_tokens: int = 512,
        timeout: float = 15.0,  # noqa: ASYNC109
    ) -> AsyncIterator[TokenChunk]:
        self.seen_system_prompts.append(messages[0].content)
        async for chunk in super().stream(messages, max_tokens=max_tokens, timeout=timeout):
            yield chunk


def _chunk(content: str) -> RetrievedChunk:
    return RetrievedChunk(
        id=uuid7(),
        source_id=uuid7(),
        source_page_id=None,
        content=content,
        heading_path=None,
        vec_rank=1,
        trgm_rank=None,
        rrf_score=0.03,
    )


@pytest.mark.parametrize("vertical", ["ecommerce", "bank", "islamic"])
async def test_engine_includes_vertical_rules_topics_and_triggers_for_each_vertical(
    vertical: str,
) -> None:
    pack = get_vertical_pack(vertical)
    llm = _RecordingLLM()
    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=llm,
        retriever=_StaticRetriever([_chunk("Approved workspace content.")]),
    )

    chunks = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(
                workspace_id=uuid7(),
                question="Tell me about your policy",
                release_version=1,
                vertical=pack.vertical,
                rules=pack.rules,
                restricted_topics=pack.restricted_topics,
                handoff_triggers=pack.handoff_triggers,
            )
        )
    ]

    assert "".join(c.text for c in chunks) == "Verified answer."
    system_prompt = llm.seen_system_prompts[0]
    assert f"Vertical: {vertical}" in system_prompt
    for rule in pack.rules:
        assert rule in system_prompt
    for topic in pack.restricted_topics:
        assert topic in system_prompt
    for trigger in pack.handoff_triggers:
        assert trigger in system_prompt


@pytest.mark.parametrize("vertical", ["ecommerce", "bank", "islamic"])
async def test_engine_uses_policy_loader_when_request_has_no_rules(vertical: str) -> None:
    pack = get_vertical_pack(vertical)
    llm = _RecordingLLM()

    async def _load_policy(_workspace_id: uuid.UUID) -> LiveAgentPolicy:
        return _policy_from_snapshot(vertical, None, knowledge_release=1)

    engine = GroundedAnswerEngine(
        embedder=FakeEmbedder(),
        llm=llm,
        retriever=_StaticRetriever([_chunk("Approved workspace content.")]),
        policy_loader=_load_policy,
    )

    _ = [
        c
        async for c in engine.stream_answer(
            AnswerRequest(workspace_id=uuid7(), question="Policy?", release_version=1)
        )
    ]

    system_prompt = llm.seen_system_prompts[0]
    for rule in pack.rules:
        assert rule in system_prompt


def test_policy_from_snapshot_falls_back_to_current_pack_when_rules_missing() -> None:
    legacy_snapshot = {"name": "Old Agent", "tone": "formal"}
    policy = _policy_from_snapshot("bank", legacy_snapshot, knowledge_release=3)

    bank_pack = get_vertical_pack("bank")
    assert policy.knowledge_release == 3
    assert policy.vertical == "bank"
    assert policy.rules == bank_pack.rules
    assert policy.restricted_topics == bank_pack.restricted_topics
    assert policy.handoff_triggers == bank_pack.handoff_triggers

    custom_snapshot = {
        "rules": ["Custom bank rule"],
        "restricted_topics": ["custom_topic"],
        "handoff_triggers": ["custom_trigger"],
    }
    custom_policy = _policy_from_snapshot("bank", custom_snapshot, knowledge_release=4)
    assert custom_policy.rules == ("Custom bank rule",)
    assert custom_policy.restricted_topics == ("custom_topic",)
    assert custom_policy.handoff_triggers == ("custom_trigger",)


async def test_live_agent_policy_reads_live_version_or_falls_back_to_workspace_pack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ws_id = uuid7()
    live_row: object | None = SimpleNamespace(
        vertical="islamic",
        knowledge_release=7,
        config_snapshot={},  # simulates pre-F5-3 version without rules
    )

    class _FakeSession:
        async def scalar(self, _stmt: object) -> object | None:
            return live_row

    @asynccontextmanager
    async def _fake_tenant_session(_ws_id: uuid.UUID) -> AsyncIterator[_FakeSession]:
        yield _FakeSession()

    async def _fake_get_workspace(_ws_id: uuid.UUID) -> SimpleNamespace:
        return SimpleNamespace(vertical="ecommerce")

    monkeypatch.setattr(agents_service, "tenant_session", _fake_tenant_session)
    monkeypatch.setattr(agents_service, "get_workspace", _fake_get_workspace)

    islamic_pack = get_vertical_pack("islamic")
    policy_from_legacy_live = await live_agent_policy(ws_id)
    assert policy_from_legacy_live.knowledge_release == 7
    assert policy_from_legacy_live.vertical == "islamic"
    assert policy_from_legacy_live.rules == islamic_pack.rules

    live_row = None
    ecommerce_pack = get_vertical_pack("ecommerce")
    fallback_policy = await live_agent_policy(ws_id)
    assert fallback_policy.knowledge_release == 1
    assert fallback_policy.vertical == "ecommerce"
    assert fallback_policy.rules == ecommerce_pack.rules
