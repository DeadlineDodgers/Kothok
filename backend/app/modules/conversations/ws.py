"""Chat WebSocket: streams Answer Engine chunks to the browser (architecture.md §7.2)."""

from functools import lru_cache

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError
from app.core.logging import get_logger
from app.modules.agents.service import live_agent_policy
from app.modules.answer_engine.engine import GroundedAnswerEngine
from app.modules.answer_engine.interface import AnswerEngine, AnswerRequest
from app.modules.auth.schemas import AuthUserResponse
from app.modules.auth.service import SESSION_COOKIE_NAME, verify_session
from app.modules.conversations.schemas import ChatDelta, ChatDone, ChatError, ChatQuestion

router = APIRouter(tags=["chat"])
_logger = get_logger(__name__)

# Custom close code (4000-4999 range): like HTTP 401.
CLOSE_UNAUTHORIZED = 4401


@lru_cache
def get_answer_engine() -> AnswerEngine:
    """Return the grounded Answer Engine (F4-3)."""
    return GroundedAnswerEngine()


def _authenticate(websocket: WebSocket, settings: Settings) -> AuthUserResponse | None:
    token = websocket.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    try:
        return verify_session(token, settings.session_secret)
    except UnauthorizedError:
        return None


async def _send(websocket: WebSocket, message: BaseModel) -> None:
    await websocket.send_text(message.model_dump_json())


@router.websocket("/ws/chat")
async def chat_socket(
    websocket: WebSocket,
    settings: Settings = Depends(get_settings),  # noqa: B008
    engine: AnswerEngine = Depends(get_answer_engine),  # noqa: B008
) -> None:
    """One socket per page; each question streams back as delta messages, then done."""
    # Browsers don't apply CORS to WebSockets, so only our own page may connect.
    if websocket.headers.get("origin") != settings.frontend_url:
        _logger.warning("chat_socket_rejected", reason="origin")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user = _authenticate(websocket, settings)
    if user is None or user.workspace_id is None:
        _logger.warning("chat_socket_rejected", reason="session")
        await websocket.close(code=CLOSE_UNAUTHORIZED)
        return
    workspace_id = user.workspace_id

    await websocket.accept()
    log = _logger.bind(workspace_id=str(workspace_id))
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                question = ChatQuestion.model_validate_json(raw)
            except ValidationError:
                await _send(websocket, ChatError(code="bad_message", message="Invalid message"))
                continue

            try:
                # Workspace comes from the signed cookie, never from the message.
                # Read release and rules per question so a publish applies mid-chat.
                policy = await live_agent_policy(workspace_id)
                request = AnswerRequest(
                    workspace_id=workspace_id,
                    question=question.text,
                    release_version=policy.knowledge_release,
                    vertical=policy.vertical,
                    rules=policy.rules,
                    restricted_topics=policy.restricted_topics,
                    handoff_triggers=policy.handoff_triggers,
                )
                async for chunk in engine.stream_answer(request):
                    if chunk.text:
                        await _send(websocket, ChatDelta(text=chunk.text))
                    if chunk.is_final:
                        await _send(websocket, ChatDone(sources=list(chunk.sources)))
            except WebSocketDisconnect:
                raise
            except Exception:
                log.exception("chat_answer_failed")
                await _send(websocket, ChatError(code="answer_failed", message="Answer failed"))
    except WebSocketDisconnect:
        log.info("chat_socket_closed")
