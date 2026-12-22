"""Answer Engine interface and stub implementation (F0-9)."""

import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

from app.providers.base import LLM, ChatMessage
from app.providers.registry import get_providers


@dataclass(frozen=True, slots=True)
class AnswerRequest:
    """Input to the Answer Engine for a single chat or voice turn."""

    workspace_id: uuid.UUID
    question: str
    release_version: int
    channel: Literal["chat", "voice"] = "chat"
    history: Sequence[ChatMessage] = ()
    vertical: str | None = None
    rules: Sequence[str] = ()
    restricted_topics: Sequence[str] = ()
    handoff_triggers: Sequence[str] = ()


@dataclass(frozen=True, slots=True)
class AnswerChunk:
    """One streamed chunk of an Answer Engine response."""

    text: str
    is_final: bool = False
    sources: tuple[str, ...] = ()


@runtime_checkable
class AnswerEngine(Protocol):
    """Streaming Answer Engine contract used by chat WebSocket and voice-agent."""

    def stream_answer(self, request: AnswerRequest) -> AsyncIterator[AnswerChunk]: ...


class StubAnswerEngine:
    """Stub Answer Engine backed by FakeLLM until real retrieval lands in F4."""

    def __init__(self, llm: LLM | None = None) -> None:
        self._llm = llm or get_providers().llm

    async def stream_answer(self, request: AnswerRequest) -> AsyncIterator[AnswerChunk]:
        """Stream a fake grounded reply for the thin slice."""
        messages: list[ChatMessage] = [
            ChatMessage(
                role="system",
                content=f"Stub assistant for workspace {request.workspace_id}.",
            ),
            *request.history,
            ChatMessage(role="user", content=request.question),
        ]
        async for token in self._llm.stream(messages):
            yield AnswerChunk(
                text=token.text,
                is_final=token.is_final,
                sources=("stub",) if token.is_final else (),
            )
