"""Signed session cookie helpers and current_user dependency."""

import base64
import hashlib
import hmac
import json

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError
from app.modules.auth.schemas import AuthUserResponse

SESSION_COOKIE_NAME = "kothok_session"


def _sign(payload_b64: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).hexdigest()


def sign_session(user: AuthUserResponse, secret: str) -> str:
    """Serialize and HMAC-SHA256 sign an AuthUserResponse for a cookie."""
    raw = json.dumps(user.model_dump(mode="json"), separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return f"{payload_b64}.{_sign(payload_b64, secret)}"


def verify_session(token: str, secret: str) -> AuthUserResponse:
    """Verify a signed session cookie value and return the user."""
    if "." not in token:
        raise UnauthorizedError("Invalid session token")
    payload_b64, sig = token.rsplit(".", 1)
    expected = _sign(payload_b64, secret)
    if not hmac.compare_digest(sig, expected):
        raise UnauthorizedError("Invalid session signature")
    try:
        raw = base64.urlsafe_b64decode(payload_b64.encode("ascii"))
        return AuthUserResponse.model_validate_json(raw)
    except Exception as exc:
        raise UnauthorizedError("Malformed session payload") from exc


def current_user(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthUserResponse:
    """FastAPI dependency returning the authenticated user from the session cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise UnauthorizedError("Not authenticated")
    return verify_session(token, settings.session_secret)
