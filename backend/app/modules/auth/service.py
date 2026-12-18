"""Session cookie, DB session, and CSRF protection helpers (FR-1.02, NFR-S-05, ADR-0018)."""

import base64
import hashlib
import hmac
import json
import secrets
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta

from fastapi import Depends, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import Settings, get_settings
from app.core.db import get_session_factory, uuid7
from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.modules.auth.oauth import GoogleUserInfo
from app.modules.auth.schemas import AuthUserResponse, WorkspaceRole, WorkspaceUser

SESSION_COOKIE_NAME = "kothok_session"
CSRF_COOKIE_NAME = "kothok_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
OAUTH_STATE_COOKIE_NAME = "kothok_oauth_state"
SESSION_TTL_DAYS = 7
_STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_CSRF_EXEMPT_PATHS = frozenset({"/api/v1/auth/dev-login"})


def _sign(payload: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def sign_state(state: str, secret: str) -> str:
    """Sign an OAuth state value for an HttpOnly cookie."""
    return f"{state}.{_sign(state, secret)}"


def verify_state(cookie_val: str | None, state: str, secret: str) -> bool:
    """Verify that the OAuth state matches the signed state cookie."""
    if not cookie_val or "." not in cookie_val or not state:
        return False
    cookie_state, sig = cookie_val.rsplit(".", 1)
    if not hmac.compare_digest(cookie_state, state):
        return False
    return hmac.compare_digest(sig, _sign(cookie_state, secret))


def sign_session(user: AuthUserResponse, secret: str) -> str:
    """Serialize and HMAC-SHA256 sign an AuthUserResponse (used by dev-login)."""
    raw = json.dumps(user.model_dump(mode="json"), separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return f"{payload_b64}.{_sign(payload_b64, secret)}"


def verify_session(token: str, secret: str) -> AuthUserResponse:
    """Verify an HMAC-signed dev session cookie value and return the user."""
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


def set_auth_cookies(
    response: Response,
    session_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Set HttpOnly session cookie and readable double-submit CSRF cookie."""
    is_prod = settings.app_env == "production"
    domain = settings.cookie_domain or None
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        domain=domain,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=is_prod,
        domain=domain,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Clear session and CSRF cookies on sign-out."""
    domain = settings.cookie_domain or None
    response.delete_cookie(key=SESSION_COOKIE_NAME, domain=domain)
    response.delete_cookie(key=CSRF_COOKIE_NAME, domain=domain)


def verify_csrf(request: Request) -> None:
    """Verify double-submit CSRF cookie matches X-CSRF-Token header (NFR-S-05)."""
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_token or not header_token:
        raise ForbiddenError("Missing CSRF token")
    if not hmac.compare_digest(cookie_token, header_token):
        raise ForbiddenError("Invalid CSRF token")


class CSRFMiddleware(BaseHTTPMiddleware):
    """Enforce CSRF on every cookie-authenticated state-changing request (NFR-S-05)."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if (
            request.method in _STATE_CHANGING_METHODS
            and SESSION_COOKIE_NAME in request.cookies
            and request.url.path not in _CSRF_EXEMPT_PATHS
        ):
            try:
                verify_csrf(request)
            except ForbiddenError as exc:
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"code": exc.code, "message": exc.message, "details": exc.details},
                )
        return await call_next(request)


async def upsert_app_user_and_create_session(user_info: GoogleUserInfo) -> str:
    """Persist verified Google user and create a server-side session; return raw token."""
    if not user_info.email_verified:
        raise UnauthorizedError("Google email is not verified")

    raw_token = secrets.token_urlsafe(32)
    token_digest = hash_token(raw_token)
    expires_at = datetime.now(UTC) + timedelta(days=SESSION_TTL_DAYS)

    factory = get_session_factory()
    try:
        async with factory() as session, session.begin():
            user_id: uuid.UUID = (
                await session.execute(
                    text("SELECT upsert_app_user(:id, :sub, :email, :name)"),
                    {
                        "id": uuid7(),
                        "sub": user_info.sub,
                        "email": user_info.email,
                        "name": user_info.name,
                    },
                )
            ).scalar_one()

            await session.execute(
                text("SELECT accept_pending_invites(:email, :uid)"),
                {"email": user_info.email, "uid": user_id},
            )

            await session.execute(
                text("SELECT create_user_session(:id, :uid, :thash, :exp, :wid)"),
                {
                    "id": uuid7(),
                    "uid": user_id,
                    "thash": token_digest,
                    "exp": expires_at,
                    "wid": None,
                },
            )
    except IntegrityError as exc:
        raise ConflictError(
            "Email is already linked to another account",
            code="account_conflict",
        ) from exc
    return raw_token


async def _resolve_db_session(raw_token: str) -> AuthUserResponse:
    token_digest = hash_token(raw_token)
    factory = get_session_factory()
    async with factory() as session, session.begin():
        row = (
            await session.execute(
                text("SELECT user_id, workspace_id, email, role FROM resolve_session(:thash)"),
                {"thash": token_digest},
            )
        ).first()
    if row is None:
        raise UnauthorizedError("Invalid or expired session")
    workspace_id = uuid.UUID(str(row.workspace_id)) if row.workspace_id else None
    return AuthUserResponse(
        user_id=uuid.UUID(str(row.user_id)),
        email=str(row.email),
        workspace_id=workspace_id,
        role=str(row.role) if row.role is not None else None,
    )


async def switch_db_session_workspace(
    raw_token: str,
    user_id: uuid.UUID,
    workspace_id: uuid.UUID,
) -> str:
    """Switch active workspace on a DB session after verifying membership."""
    token_digest = hash_token(raw_token)
    factory = get_session_factory()
    async with factory() as session, session.begin():
        role: str | None = (
            await session.execute(
                text("SELECT switch_session_workspace(:thash, :uid, :wid)"),
                {"thash": token_digest, "uid": user_id, "wid": workspace_id},
            )
        ).scalar_one()
    if role is None:
        raise ForbiddenError("Not a member of this workspace")
    return role


async def revoke_db_session(raw_token: str) -> None:
    """Revoke a server-side session row if token is an opaque DB token."""
    # TODO(#32): Add arq cron job in scheduler to purge expired and revoked sessions.
    if "." in raw_token:
        return
    token_digest = hash_token(raw_token)
    factory = get_session_factory()
    async with factory() as session, session.begin():
        await session.execute(
            text("SELECT revoke_user_session(:thash)"),
            {"thash": token_digest},
        )


async def current_user(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthUserResponse:
    """FastAPI dependency returning the authenticated user from the session cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise UnauthorizedError("Not authenticated")
    if "." in token:
        if settings.app_env == "production":
            raise UnauthorizedError("Dev session tokens are disabled in production")
        return verify_session(token, settings.session_secret)
    return await _resolve_db_session(token)


async def current_workspace_user(
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> WorkspaceUser:
    """Require an active workspace and role on workspace-scoped routes (FR-1.06)."""
    if user.workspace_id is None or user.role is None:
        raise ForbiddenError("Create or choose a workspace first")
    return WorkspaceUser(
        user_id=user.user_id,
        email=user.email,
        workspace_id=user.workspace_id,
        role=user.role,
    )


def require_role(*allowed_roles: WorkspaceRole) -> Callable[..., Awaitable[WorkspaceUser]]:
    """FastAPI dependency enforcing workspace membership and role (FR-1.06)."""

    async def _check(
        user: WorkspaceUser = Depends(current_workspace_user),  # noqa: B008
    ) -> WorkspaceUser:
        if user.role not in allowed_roles:
            raise ForbiddenError("Insufficient role for this action")
        return user

    return _check
