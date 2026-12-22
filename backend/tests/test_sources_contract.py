"""Contract and auth tests for the F2-1 sources and vocabulary skeleton."""

import uuid

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_client() -> TestClient:
    settings = Settings(app_env="local", dev_login_enabled=True, session_secret="test-secret")
    return TestClient(create_app(settings))


def _login(client: TestClient, workspace_id: uuid.UUID) -> None:
    res = client.post(
        "/api/v1/auth/dev-login",
        json={"email": "owner@example.com", "workspace_id": str(workspace_id), "role": "owner"},
    )
    assert res.status_code == 200
    client.headers["X-CSRF-Token"] = client.cookies["kothok_csrf"]


def test_sources_routes_require_session_cookie() -> None:
    """Every sources and vocabulary route rejects unauthenticated requests with 401."""
    client = _make_client()
    sample_id = uuid.uuid4()

    assert client.get("/api/v1/sources").status_code == 401
    url_resp = client.post("/api/v1/sources/url", json={"url": "https://example.com"})
    assert url_resp.status_code == 401
    assert (
        client.post(
            "/api/v1/sources/manual",
            json={"title": "Hours", "content": "Open 9-5"},
        ).status_code
        == 401
    )
    assert client.get(f"/api/v1/sources/{sample_id}").status_code == 401
    assert client.delete(f"/api/v1/sources/{sample_id}").status_code == 401
    assert client.get("/api/v1/vocabulary").status_code == 401
    assert client.post("/api/v1/vocabulary", json={"term": "কথক"}).status_code == 401
    assert client.delete(f"/api/v1/vocabulary/{sample_id}").status_code == 401


def test_sources_and_vocabulary_contract_shapes() -> None:
    """Manual notes and vocabulary reject bad input (saving is in test_sources_manual_*)."""
    client = _make_client()
    _login(client, uuid.uuid4())

    for path, body in (
        ("sources/manual", {"title": "Return policy"}),
        ("sources/manual", {"title": "Return policy", "content": "   "}),
        ("vocabulary", {"variants": ["bkash"]}),
        ("vocabulary", {"term": "bKash", "workspace_id": str(uuid.uuid4())}),
    ):
        res = client.post(f"/api/v1/{path}", json=body)
        assert res.status_code == 422, (path, body)
        assert res.json()["code"] == "validation_error"


def test_upload_rejects_a_file_that_is_not_a_pdf() -> None:
    """The upload route checks the file content, not just its name (F2-3)."""
    client = _make_client()
    _login(client, uuid.uuid4())

    res = client.post(
        "/api/v1/sources/upload",
        files={"file": ("catalog.pdf", b"not a pdf at all", "application/pdf")},
        data={"title": "Catalog"},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_file"
