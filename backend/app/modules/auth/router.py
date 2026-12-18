"""Auth routes (Google OAuth, logout, switch-workspace stubs + dev-login)."""

import uuid

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, NotFoundError
from app.modules.auth.schemas import (
    AuthUserResponse,
    DevLoginRequest,
    SwitchWorkspaceRequest,
)
from app.modules.auth.service import SESSION_COOKIE_NAME, current_user, sign_session

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google/login")
async def google_login() -> dict[str, str]:
    """Start Google OAuth login flow."""
    # TODO(#32): Redirect to Google OAuth with signed state cookie (ADR-0018).
    return {"status": "stub", "provider": "google"}


@router.get("/google/callback")
async def google_callback(code: str = "stub-code", state: str = "stub-state") -> dict[str, str]:
    """Handle Google OAuth callback and issue session + CSRF cookies."""
    # TODO(#32): Verify state, exchange code, upsert user, accept invites, set cookies.
    _ = (code, state)
    return {"status": "stub"}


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
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        domain=settings.cookie_domain or None,
    )
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    _user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> None:
    """Sign out and clear session cookies."""
    # TODO(#32): Revoke session row in DB and verify CSRF token.
    response.delete_cookie(key=SESSION_COOKIE_NAME)


@router.get("/me", response_model=AuthUserResponse)
async def get_me(user: AuthUserResponse = Depends(current_user)) -> AuthUserResponse:  # noqa: B008
    """Return the currently signed-in user from the session cookie."""
    return user


@router.post("/switch-workspace", response_model=AuthUserResponse)
async def switch_workspace(
    body: SwitchWorkspaceRequest,
    user: AuthUserResponse = Depends(current_user),  # noqa: B008
) -> AuthUserResponse:
    """Switch the signed-in user's active workspace."""
    # TODO(#33): Verify membership in body.workspace_id and update session workspace_id.
    return AuthUserResponse(
        user_id=user.user_id,
        email=user.email,
        workspace_id=body.workspace_id,
        role=user.role,
    )
