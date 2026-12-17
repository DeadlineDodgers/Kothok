"""Auth routes (dev-only login stub for F0-9; Google OAuth added in F1-2)."""

import uuid

from fastapi import APIRouter, Depends, Response

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, NotFoundError
from app.modules.auth.schemas import AuthUserResponse, DevLoginRequest
from app.modules.auth.service import SESSION_COOKIE_NAME, current_user, sign_session

router = APIRouter(prefix="/auth", tags=["auth"])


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


@router.get("/me", response_model=AuthUserResponse)
async def get_me(user: AuthUserResponse = Depends(current_user)) -> AuthUserResponse:  # noqa: B008
    """Return the currently signed-in user from the session cookie."""
    return user
