"""Google OAuth2 client using Authlib (ADR-0018)."""

from dataclasses import dataclass
from typing import Any, Protocol

from authlib.integrations.httpx_client import AsyncOAuth2Client  # type: ignore[import-untyped]
from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.errors import AppError, UnauthorizedError

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


@dataclass(frozen=True, slots=True)
class GoogleUserInfo:
    """Verified user profile fields returned by Google OAuth."""

    sub: str
    email: str
    name: str
    email_verified: bool = True


class GoogleOAuthProvider(Protocol):
    """Protocol for Google OAuth exchange (allows deterministic fakes in tests)."""

    def build_authorize_url(self, redirect_uri: str, state: str) -> str: ...

    async def exchange_code(self, code: str, redirect_uri: str) -> GoogleUserInfo: ...


class AuthlibGoogleOAuth:
    """Real Google OAuth2 adapter powered by Authlib AsyncOAuth2Client."""

    def __init__(self, client_id: str, client_secret: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret

    def build_authorize_url(self, redirect_uri: str, state: str) -> str:
        client = AsyncOAuth2Client(
            client_id=self._client_id,
            client_secret=self._client_secret,
            scope="openid email profile",
            redirect_uri=redirect_uri,
        )
        url, _ = client.create_authorization_url(GOOGLE_AUTH_URL, state=state)
        return str(url)

    async def exchange_code(self, code: str, redirect_uri: str) -> GoogleUserInfo:
        async with AsyncOAuth2Client(
            client_id=self._client_id,
            client_secret=self._client_secret,
            redirect_uri=redirect_uri,
        ) as client:
            await client.fetch_token(GOOGLE_TOKEN_URL, code=code)
            resp = await client.get(GOOGLE_USERINFO_URL)
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()

        if not bool(data.get("email_verified", False)):
            raise UnauthorizedError("Google email is not verified")

        return GoogleUserInfo(
            sub=str(data["sub"]),
            email=str(data["email"]).lower(),
            name=str(data.get("name") or data["email"]),
            email_verified=True,
        )


def get_google_oauth(
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> GoogleOAuthProvider:
    """FastAPI dependency returning the configured Google OAuth provider."""
    if not settings.google_client_id or not settings.google_client_secret:
        raise AppError(
            "Google OAuth is not configured",
            code="oauth_not_configured",
            status_code=503,
        )
    return AuthlibGoogleOAuth(settings.google_client_id, settings.google_client_secret)
