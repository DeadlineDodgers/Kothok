"""Auth routes: Google OAuth, session cookie, CSRF, logout, dev-login (F1-2)."""

import secrets
import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.modules.auth.oauth import GoogleOAuthProvider, get_google_oauth
from app.modules.auth.schemas import (
    AuthUserResponse,
    DevLoginRequest,
    SwitchWorkspaceRequest,
)
from app.modules.auth.service import (
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    clear_auth_cookies,
    current_user,
    revoke_db_session,
    set_auth_cookies,
    sign_session,
    sign_state,
    switch_db_session_workspace,
    upsert_app_user_and_create_session,
    verify_csrf,
    verify_state,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _google_redirect_uri(settings: Settings) -> str:
    return f"{settings.api_url.rstrip('/')}/api/v1/auth/google/callback"


@router.get("/google/login")
async def google_login(
    settings: Settings = Depends(get_settings),  # noqa: B008
    oauth: GoogleOAuthProvider = Depends(get_google_oauth),  # noqa: B008
) -> RedirectResponse:
    """Start Google OAuth login flow (FR-1.01, ADR-0018)."""
    state = secrets.token_urlsafe(24)
    url = oauth.build_authorize_url(_google_redirect_uri(settings), state)
    resp = RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)
    resp.set_cookie(
        key=OAUTH_STATE_COOKIE_NAME,
        value=sign_state(state, settings.session_secret),
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "production",
        max_age=600,
    )
    return resp


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str,
    state: str,
    settings: Settings = Depends(get_settings),  # noqa: B008
    oauth: GoogleOAuthProvider = Depends(get_google_oauth),  # noqa: B008
) -> RedirectResponse:
    """Verify OAuth state, exchange code, create DB session, and set cookies."""
    state_cookie = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    if not verify_state(state_cookie, state, settings.session_secret):
        raise AppError("Invalid OAuth state", code="invalid_oauth_state", status_code=400)

    user_info = await oauth.exchange_code(code, _google_redirect_uri(settings))
    raw_token = await upsert_app_user_and_create_session(user_info)
    csrf_token = secrets.token_urlsafe(24)

    redirect_url = f"{settings.frontend_url.rstrip('/')}/dashboard"
    resp = RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
    set_auth_cookies(resp, raw_token, csrf_token, settings)
    resp.delete_cookie(key=OAUTH_STATE_COOKIE_NAME)
    return resp


@router.post("/dev-login", response_model=AuthUserResponse)
async def dev_login(
    body: DevLoginRequest,
    response: Response,
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthUserResponse:
    """Development-only sign-in stub; always disabled in production (FR-1.08)."""
    if settings.app_env == "production":
        raise NotFoundError("Not found")
    if not settings.dev_login_enabled:
        raise ForbiddenError("Dev login is disabled")

    user_id = uuid.uuid5(uuid.NAMESPACE_DNS, f"dev:{body.email}")
    user = AuthUserResponse(
        user_id=user_id,
        email=body.email,
        workspace_id=body.workspace_id,
        role=body.role,
    )
    token = sign_session(user, settings.session_secret)
    csrf_token = secrets.token_urlsafe(24)
    set_auth_cookies(response, token, csrf_token, settings)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),  # noqa: B008
    _user: AuthUserResponse = Depends(current_user),  # noqa: B008
    _csrf: None = Depends(verify_csrf),  # noqa: B008
) -> None:
    """Revoke DB session (if any) and clear session + CSRF cookies (FR-1.02)."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        await revoke_db_session(token)
    clear_auth_cookies(response, settings)


@router.get("/me", response_model=AuthUserResponse)
async def get_me(user: AuthUserResponse = Depends(current_user)) -> AuthUserResponse:  # noqa: B008
    """Return the currently signed-in user from the session cookie."""
    return user


@router.post("/switch-workspace", response_model=AuthUserResponse)
async def switch_workspace(
    request: Request,
    response: Response,
    body: SwitchWorkspaceRequest,
    settings: Settings = Depends(get_settings),  # noqa: B008
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
    _csrf: None = Depends(verify_csrf),  # noqa: B008
) -> AuthUserResponse:
    """Switch the signed-in user's active workspace (FR-1.07)."""
    token = request.cookies.get(SESSION_COOKIE_NAME) or ""
    if "." not in token:
        role = await switch_db_session_workspace(token, user.user_id, body.workspace_id)
        return AuthUserResponse(
            user_id=user.user_id,
            email=user.email,
            workspace_id=body.workspace_id,
            role=role,
        )

    updated = AuthUserResponse(
        user_id=user.user_id,
        email=user.email,
        workspace_id=body.workspace_id,
        role=user.role,
    )
    new_token = sign_session(updated, settings.session_secret)
    csrf_token = request.cookies.get("kothok_csrf") or secrets.token_urlsafe(24)
    set_auth_cookies(response, new_token, csrf_token, settings)
    return updated
