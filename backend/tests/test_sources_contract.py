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
    """Stub routes for F2-3..F2-6 keep 403 role checks and return 501 not_implemented."""
    client = _make_client()
    ws_id = uuid.uuid4()
    _login(client, ws_id)

    upload_res = client.post(
        "/api/v1/sources/upload",
        files={"file": ("catalog.pdf", b"%PDF-1.4 stub", "application/pdf")},
        data={"title": "Catalog"},
    )
    assert upload_res.status_code == 501
    assert upload_res.json()["code"] == "not_implemented"

    manual_res = client.post(
        "/api/v1/sources/manual",
        json={"title": "Return policy", "content": "7 days"},
    )
    assert manual_res.status_code == 501
    assert manual_res.json()["code"] == "not_implemented"

    vocab_res = client.post(
        "/api/v1/vocabulary",
        json={"term": "বিকাশ", "variants": ["bkash", "bKash"], "pronunciation": "bi-kash"},
    )
    assert vocab_res.status_code == 501
    assert vocab_res.json()["code"] == "not_implemented"

    list_vocab = client.get("/api/v1/vocabulary")
    assert list_vocab.status_code == 501
    assert list_vocab.json()["code"] == "not_implemented"

    del_vocab = client.delete(f"/api/v1/vocabulary/{uuid.uuid4()}")
    assert del_vocab.status_code == 501
    assert del_vocab.json()["code"] == "not_implemented"
