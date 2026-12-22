"""Contract and auth tests for the F5-1 agent builder and audit log skeleton."""

import uuid

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_client() -> TestClient:
    settings = Settings(app_env="local", dev_login_enabled=True, session_secret="test-secret")
    return TestClient(create_app(settings))


def _login(client: TestClient, workspace_id: uuid.UUID, *, role: str = "owner") -> None:
    res = client.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{role}@example.com", "workspace_id": str(workspace_id), "role": role},
    )
    assert res.status_code == 200
    client.headers["X-CSRF-Token"] = client.cookies["kothok_csrf"]


def test_agents_routes_require_session_cookie() -> None:
    """Every agent and audit-log route rejects unauthenticated requests with 401."""
    client = _make_client()
    sample_id = uuid.uuid4()

    assert client.get("/api/v1/agents/versions").status_code == 401
    assert client.get(f"/api/v1/agents/versions/{sample_id}").status_code == 401
    assert client.post("/api/v1/agents/generate", json={"name": "Shop Bot"}).status_code == 401
    assert (
        client.post(
            "/api/v1/agents/versions",
            json={
                "name": "Shop Bot",
                "tone": "friendly",
                "voice": "bn-BD-default",
                "greeting": "Hi, I am an AI assistant.",
                "languages": ["bn"],
            },
        ).status_code
        == 401
    )
    assert client.post(f"/api/v1/agents/versions/{sample_id}/restore").status_code == 401
    assert client.post(f"/api/v1/agents/versions/{sample_id}/publish").status_code == 401
    assert client.get("/api/v1/agents/vertical-pack").status_code == 401
    assert client.get("/api/v1/audit-logs").status_code == 401


def test_agents_and_audit_logs_contract_shapes() -> None:
    """Staff gets 403, bad bodies get 422, and publish/restore answer 501 until slice B."""
    client = _make_client()
    ws_id = uuid.uuid4()

    # Staff cannot create an agent version (403)
    _login(client, ws_id, role="staff")
    staff_res = client.post(
        "/api/v1/agents/versions",
        json={
            "name": "Staff Bot",
            "tone": "friendly",
            "voice": "bn-BD-default",
            "greeting": "Hi, I am an AI assistant.",
            "languages": ["bn"],
        },
    )
    assert staff_res.status_code == 403

    # Owner flow
    _login(client, ws_id, role="owner")

    # Unknown field in request body is rejected (422)
    extra_res = client.post(
        "/api/v1/agents/versions",
        json={
            "name": "Bad Bot",
            "tone": "friendly",
            "voice": "bn-BD-default",
            "greeting": "Hi, I am an AI assistant.",
            "languages": ["bn", "mixed"],
            "knowledge_release": 99,
        },
    )
    assert extra_res.status_code == 422

    # A greeting that hides the virtual assistant is rejected (422, FR-5.03)
    hidden_res = client.post(
        "/api/v1/agents/versions",
        json={
            "name": "Rahim",
            "tone": "friendly",
            "voice": "bn-BD-default",
            "greeting": "Hi, I am Rahim from the shop.",
            "languages": ["bn"],
        },
    )
    assert hidden_res.status_code == 422
    assert hidden_res.json()["details"]["errors"][0]["type"] == "ai_disclosure_missing"

    # Not built yet: publish/restore (F5-2 slice B); the vertical pack is a stub (F5-3).
    # Saved versions and audit entries are covered in test_agents_api.py.
    ver_id = uuid.uuid4()
    for action in ("restore", "publish"):
        res = client.post(f"/api/v1/agents/versions/{ver_id}/{action}")
        assert (res.status_code, res.json()["code"]) == (501, "not_implemented")
    assert client.get("/api/v1/agents/vertical-pack").status_code == 200

    _login(client, ws_id, role="staff")
    assert client.get("/api/v1/audit-logs").status_code == 403
