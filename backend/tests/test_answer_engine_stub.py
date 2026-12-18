"""Tests for AnswerEngine protocol and StubAnswerEngine."""

import uuid

from app.modules.answer_engine.interface import (
    AnswerChunk,
    AnswerEngine,
    AnswerRequest,
    StubAnswerEngine,
)
from app.providers.fakes import FakeLLM


async def test_stub_answer_engine_satisfies_protocol_and_streams() -> None:
    engine = StubAnswerEngine(llm=FakeLLM(response_text="Hello from stub!"))
    assert isinstance(engine, AnswerEngine)

    req = AnswerRequest(
        workspace_id=uuid.UUID("01933b4a-0000-7000-8000-000000000001"),
        question="What is your return policy?",
        release_version=1,
        channel="chat",
    )
    chunks: list[AnswerChunk] = [chunk async for chunk in engine.stream_answer(req)]

    assert len(chunks) >= 2
    assert chunks[-1].is_final is True
    assert chunks[-1].sources == ("stub",)
    full_text = "".join(c.text for c in chunks)
    assert "Hello from stub!" in full_text
