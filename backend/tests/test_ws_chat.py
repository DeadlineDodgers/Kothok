"""Tests for the thin-slice WebSocket chat endpoint (/api/v1/ws/chat)."""

from typing import Any

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_ws_chat_streams_stub_tokens_and_done() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))
    client = TestClient(app)

    with client.websocket_connect("/api/v1/ws/chat") as ws:
        ws.send_json({"question": "What is your return policy?"})
        frames: list[dict[str, Any]] = []
        while True:
            frame = ws.receive_json()
            frames.append(frame)
            if frame["type"] in ("done", "error"):
                break

    tokens = [f["text"] for f in frames if f["type"] == "token"]
    assert len(tokens) >= 1
    assert frames[-1] == {"type": "done", "sources": ["stub"]}


def test_ws_chat_rejects_empty_question() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret"))
    client = TestClient(app)

    with client.websocket_connect("/api/v1/ws/chat") as ws:
        ws.send_json({"question": "   "})
        frame = ws.receive_json()

    assert frame == {"type": "error", "message": "Question cannot be empty"}
