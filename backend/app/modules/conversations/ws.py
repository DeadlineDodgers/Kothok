"""WebSocket chat endpoint streaming StubAnswerEngine replies (F0-10, ADR-0015)."""

import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.answer_engine.interface import AnswerRequest, StubAnswerEngine
from app.modules.auth.schemas import DEFAULT_DEV_WORKSPACE_ID
from app.modules.auth.service import SESSION_COOKIE_NAME, verify_session

router = APIRouter(tags=["conversations"])
_logger = get_logger(__name__)


def _resolve_workspace_id(websocket: WebSocket) -> uuid.UUID | None:
    """Resolve workspace_id from session cookie, or default dev workspace outside production."""
    settings = get_settings()
    token = websocket.cookies.get(SESSION_COOKIE_NAME)
    if token:
        try:
            return verify_session(token, settings.session_secret).workspace_id
        except Exception:
            return None
    if settings.app_env != "production":
        return DEFAULT_DEV_WORKSPACE_ID
    return None


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket) -> None:
    """Accept a chat WebSocket and stream AnswerEngine chunks as JSON frames."""
    workspace_id = _resolve_workspace_id(websocket)
    if workspace_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    engine = StubAnswerEngine()

    try:
        while True:
            payload = await websocket.receive_json()
            question = str(payload.get("question", "")).strip()
            if not question:
                await websocket.send_json({"type": "error", "message": "Question cannot be empty"})
                continue

            request = AnswerRequest(
                workspace_id=workspace_id,
                question=question,
                channel="chat",
            )
            try:
                async for chunk in engine.stream_answer(request):
                    if chunk.text:
                        await websocket.send_json({"type": "token", "text": chunk.text})
                    if chunk.is_final:
                        await websocket.send_json({"type": "done", "sources": list(chunk.sources)})
            except Exception:
                _logger.exception("ws_chat_stream_error")
                await websocket.send_json(
                    {"type": "error", "message": "Unable to generate response"}
                )
    except WebSocketDisconnect:
        return
