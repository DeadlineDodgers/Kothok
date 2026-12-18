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
    """Authenticated requests return the expected F2-1 contract shapes."""
    client = _make_client()
    ws_id = uuid.uuid4()
    _login(client, ws_id)

    url_res = client.post("/api/v1/sources/url", json={"url": "https://shop.example.com/"})
    assert url_res.status_code == 201
    assert url_res.json()["workspace_id"] == str(ws_id)
    assert url_res.json()["kind"] == "url"
    assert url_res.json()["status"] == "pending"

    upload_res = client.post(
        "/api/v1/sources/upload",
        files={"file": ("catalog.pdf", b"%PDF-1.4 stub", "application/pdf")},
        data={"title": "Catalog"},
    )
    assert upload_res.status_code == 201
    assert upload_res.json()["kind"] == "file"
    assert upload_res.json()["title"] == "Catalog"

    manual_res = client.post(
        "/api/v1/sources/manual",
        json={"title": "Return policy", "content": "7 days"},
    )
    assert manual_res.status_code == 201
    assert manual_res.json()["kind"] == "manual"

    list_res = client.get("/api/v1/sources")
    assert list_res.status_code == 200
    assert len(list_res.json()["items"]) == 1

    src_id = url_res.json()["id"]
    assert client.get(f"/api/v1/sources/{src_id}").status_code == 200
    assert client.delete(f"/api/v1/sources/{src_id}").status_code == 204

    vocab_res = client.post(
        "/api/v1/vocabulary",
        json={"term": "বিকাশ", "variants": ["bkash", "bKash"], "pronunciation": "bi-kash"},
    )
    assert vocab_res.status_code == 201
    assert vocab_res.json()["term"] == "বিকাশ"
    assert client.get("/api/v1/vocabulary").status_code == 200
    assert client.delete(f"/api/v1/vocabulary/{vocab_res.json()['id']}").status_code == 204
