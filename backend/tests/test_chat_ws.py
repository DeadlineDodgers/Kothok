"""Tests for the chat WebSocket thin slice (F0-10)."""

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.db import get_engine
from app.main import create_app
from app.modules.agents.schemas import LiveAgentPolicy
from app.modules.agents.service import live_agent_policy as real_live_agent_policy
from app.modules.answer_engine.interface import AnswerChunk, AnswerRequest, StubAnswerEngine
from app.modules.auth.schemas import AuthUserResponse
from app.modules.auth.service import SESSION_COOKIE_NAME, sign_session
from app.modules.conversations import ws as chat_ws
from app.modules.conversations.ws import CLOSE_UNAUTHORIZED, get_answer_engine
from app.providers.fakes import FakeLLM
from app.verticals import ECOMMERCE_PACK
from scripts.seed import seed_demo_workspaces

SECRET = "test-secret"
FRONTEND = "http://localhost:3000"
SHOP_ID = uuid.UUID("0193a000-0000-7000-8000-000000000001")
OTHER_ID = uuid.UUID("0193a000-0000-7000-8000-000000000002")


class FakeReleases:
    """Stands in for the live version lookup, so these tests need no database."""

    def __init__(self) -> None:
        self.release = 1
        self.fail = False
        self.asked_for: list[uuid.UUID] = []

    async def __call__(self, workspace_id: uuid.UUID) -> LiveAgentPolicy:
        self.asked_for.append(workspace_id)
        if self.fail:
            raise ConnectionError("database down")
        return LiveAgentPolicy(
            knowledge_release=self.release,
            vertical=ECOMMERCE_PACK.vertical,
            rules=ECOMMERCE_PACK.rules,
            restricted_topics=ECOMMERCE_PACK.restricted_topics,
            handoff_triggers=ECOMMERCE_PACK.handoff_triggers,
        )


@pytest.fixture(autouse=True)
def releases(monkeypatch: pytest.MonkeyPatch) -> FakeReleases:
    fake = FakeReleases()
    monkeypatch.setattr(chat_ws, "live_agent_policy", fake)
    return fake


class RecordingEngine:
    """Streams two words, or fails after them, and records each request."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.requests: list[AnswerRequest] = []

    async def stream_answer(self, request: AnswerRequest) -> AsyncIterator[AnswerChunk]:
        self.requests.append(request)
        yield AnswerChunk(text="Hello")
        yield AnswerChunk(text=" there")
        if self.fail:
            raise RuntimeError("engine broke")
        yield AnswerChunk(text="", is_final=True, sources=("stub",))


def _client(engine: object | None = None) -> TestClient:
    app = create_app(
        Settings(
            app_env="local",
            session_secret=SECRET,
            frontend_url=FRONTEND,
            dev_login_enabled=True,
        )
    )
    if engine is not None:
        app.dependency_overrides[get_answer_engine] = lambda: engine
    return TestClient(app)


def _headers(workspace_id: uuid.UUID = SHOP_ID, origin: str = FRONTEND) -> dict[str, str]:
    user = AuthUserResponse(
        user_id=uuid.uuid4(), email="owner@demo.local", workspace_id=workspace_id, role="owner"
    )
    return {"origin": origin, "cookie": f"{SESSION_COOKIE_NAME}={sign_session(user, SECRET)}"}


def test_streams_stub_reply_as_deltas_then_done() -> None:
    text = "Hello from the stub"
    client = _client(StubAnswerEngine(llm=FakeLLM(response_text=text)))
    with client.websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        ws.send_json({"type": "question", "text": "hi"})
        deltas: list[str] = []
        while (msg := ws.receive_json())["type"] == "delta":
            deltas.append(msg["text"])

    assert len(deltas) > 1
    assert "".join(deltas) == text
    assert msg == {"type": "done", "sources": ["stub"]}


def test_workspace_comes_from_cookie_not_message() -> None:
    engine = RecordingEngine()
    with _client(engine).websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        ws.send_json({"type": "question", "text": "hi", "workspace_id": str(OTHER_ID)})
        while ws.receive_json()["type"] != "done":
            pass

    assert engine.requests[0].workspace_id == SHOP_ID


def _close_code(headers: dict[str, str]) -> int:
    with (
        pytest.raises(WebSocketDisconnect) as exc,
        _client().websocket_connect("/api/v1/ws/chat", headers=headers),
    ):
        pass
    return exc.value.code


def test_rejects_missing_or_tampered_cookie() -> None:
    assert _close_code({"origin": FRONTEND}) == CLOSE_UNAUTHORIZED
    bad = {"origin": FRONTEND, "cookie": f"{SESSION_COOKIE_NAME}=e30=.badsignature"}
    assert _close_code(bad) == CLOSE_UNAUTHORIZED


def test_rejects_other_origin() -> None:
    assert _close_code(_headers(origin="https://evil.example")) == 1008


def test_engine_failure_sends_error_and_socket_stays_open() -> None:
    engine = RecordingEngine(fail=True)
    with _client(engine).websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        ws.send_json({"type": "question", "text": "hi"})
        assert ws.receive_json() == {"type": "delta", "text": "Hello"}
        assert ws.receive_json() == {"type": "delta", "text": " there"}
        assert ws.receive_json()["code"] == "answer_failed"

        ws.send_json({"type": "question", "text": "again"})
        assert ws.receive_json()["type"] == "delta"

    assert len(engine.requests) == 2


def test_publish_during_a_chat_applies_to_the_next_question(releases: FakeReleases) -> None:
    engine = RecordingEngine()
    with _client(engine).websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        for release in (3, 4):
            releases.release = release
            ws.send_json({"type": "question", "text": "hi"})
            while ws.receive_json()["type"] != "done":
                pass

    assert [r.release_version for r in engine.requests] == [3, 4]
    assert releases.asked_for == [SHOP_ID, SHOP_ID]


def test_release_lookup_failure_sends_error_and_socket_stays_open(releases: FakeReleases) -> None:
    engine = RecordingEngine()
    releases.fail = True
    with _client(engine).websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        ws.send_json({"type": "question", "text": "hi"})
        assert ws.receive_json()["code"] == "answer_failed"
        assert engine.requests == []

        releases.fail = False
        ws.send_json({"type": "question", "text": "again"})
        assert ws.receive_json()["type"] == "delta"


def test_bad_message_gets_error() -> None:
    with _client(RecordingEngine()).websocket_connect("/api/v1/ws/chat", headers=_headers()) as ws:
        ws.send_text("not json")
        assert ws.receive_json()["code"] == "bad_message"
        ws.send_json({"type": "question", "text": ""})
        assert ws.receive_json()["code"] == "bad_message"


def test_cors_allows_frontend_with_credentials() -> None:
    resp = _client().options(
        "/api/v1/auth/dev-login",
        headers={"origin": FRONTEND, "access-control-request-method": "POST"},
    )
    assert resp.headers["access-control-allow-origin"] == FRONTEND
    assert resp.headers["access-control-allow-credentials"] == "true"

    other = _client().options(
        "/api/v1/auth/dev-login",
        headers={"origin": "https://evil.example", "access-control-request-method": "POST"},
    )
    assert "access-control-allow-origin" not in other.headers


async def test_dev_login_chat_gets_answer_without_mocking_policy(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = database_url
    monkeypatch.setattr(chat_ws, "live_agent_policy", real_live_agent_policy)
    await seed_demo_workspaces()
    await get_engine().dispose()

    engine = RecordingEngine()

    def _run_dev_login_chat() -> None:
        client = _client(engine)
        login = client.post(
            "/api/v1/auth/dev-login",
            json={
                "email": "owner@demo.local",
                "workspace_id": str(SHOP_ID),
                "role": "owner",
            },
        )
        assert login.status_code == 200
        with client.websocket_connect("/api/v1/ws/chat", headers={"origin": FRONTEND}) as ws:
            ws.send_json({"type": "question", "text": "Delivery charge?"})
            assert ws.receive_json() == {"type": "delta", "text": "Hello"}
            assert ws.receive_json() == {"type": "delta", "text": " there"}
            assert ws.receive_json() == {"type": "done", "sources": ["stub"]}

    await asyncio.to_thread(_run_dev_login_chat)
    assert len(engine.requests) == 1
    assert engine.requests[0].vertical == "ecommerce"
    assert engine.requests[0].rules == ECOMMERCE_PACK.rules
