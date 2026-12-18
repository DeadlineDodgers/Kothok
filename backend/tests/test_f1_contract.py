"""Contract tests for F1-1 auth and workspace endpoints."""

import uuid

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


async def test_f1_auth_and_workspace_contract_stubs() -> None:
    app = create_app(Settings(app_env="ci", session_secret="test-secret", dev_login_enabled=True))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated workspace access is rejected
        unauth = await client.get("/api/v1/workspaces")
        assert unauth.status_code == 401

        # Google OAuth unconfigured returns 503
        g_login = await client.get("/api/v1/auth/google/login")
        assert g_login.status_code == 503

        # Sign in with dev-login to exercise authenticated contract stubs
        login = await client.post("/api/v1/auth/dev-login", json={})
        assert login.status_code == 200
        user = login.json()
        csrf_headers = {"X-CSRF-Token": client.cookies["kothok_csrf"]}

        ws_list = await client.get("/api/v1/workspaces")
        assert ws_list.status_code == 200
        assert len(ws_list.json()) == 1

        created = await client.post(
            "/api/v1/workspaces",
            json={
                "name": "Dhaka Books",
                "website_url": "https://dhakabooks.example",
                "vertical": "ecommerce",
            },
            headers=csrf_headers,
        )
        assert created.status_code == 201
        ws_id = created.json()["id"]

        members = await client.get(f"/api/v1/workspaces/{ws_id}/members")
        assert members.status_code == 200

        invite = await client.post(
            f"/api/v1/workspaces/{ws_id}/invites",
            json={"email": "staff@dhakabooks.example", "role": "staff"},
            headers=csrf_headers,
        )
        assert invite.status_code == 201

        updated = await client.patch(
            f"/api/v1/workspaces/{ws_id}/members/{user['user_id']}",
            json={"role": "reviewer"},
            headers=csrf_headers,
        )
        assert updated.status_code == 200
        assert updated.json()["role"] == "reviewer"

        switched = await client.post(
            "/api/v1/auth/switch-workspace",
            json={"workspace_id": str(uuid.UUID(ws_id))},
            headers=csrf_headers,
        )
        assert switched.status_code == 200

        logged_out = await client.post("/api/v1/auth/logout", headers=csrf_headers)
        assert logged_out.status_code == 204
