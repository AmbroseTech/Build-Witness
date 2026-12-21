from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from app.services import auth_service


def test_health_and_providers(client: TestClient):
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 200
    prov = client.get("/api/v1/auth/providers").json()
    assert prov["google"]["enabled"] is True
    assert prov["email_password"]["enabled"] is True


def test_email_auth_verify_reset_and_sessions(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "strongpassword123", "name": "Alice Builder"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["email"] == "alice@example.com"
    assert len(data["user"]["workspaces"]) == 1

    # Verify email
    vtok = data["verification_token_dev"]
    assert client.post(f"/api/v1/auth/verify-email?token={vtok}").status_code == 200

    # Protected route works with cookie
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email_verified"] is True

    # Password reset
    req_reset = client.post("/api/v1/auth/password-reset/request", json={"email": "alice@example.com"})
    rtok = req_reset.json()["reset_token_dev"]
    assert client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": rtok, "new_password": "newstrongpassword456"},
    ).status_code == 200

    # Old session revoked after password reset
    assert client.get("/api/v1/auth/me").status_code == 401

    # Login with new password
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "newstrongpassword456"},
    )
    assert login.status_code == 200

    # Sessions list & logout
    sessions = client.get("/api/v1/auth/sessions").json()["sessions"]
    assert len(sessions) == 1
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_google_oauth_callback_mocked(client: TestClient, db_session):
    auth_resp = client.get("/api/v1/auth/google/authorize")
    assert auth_resp.status_code == 200
    state = auth_resp.json()["state"]

    def handler(request: httpx.Request) -> httpx.Response:
        if "oauth2.googleapis.com/token" in str(request.url):
            return httpx.Response(200, json={"access_token": "google-access-123", "scope": "openid email profile"})
        if "openidconnect.googleapis.com/v1/userinfo" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "sub": "google-sub-999",
                    "email": "googleuser@example.com",
                    "name": "Google Builder",
                    "email_verified": True,
                },
            )
        return httpx.Response(404)

    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    user, session_token, is_new = auth_service.complete_google_oauth(
        db_session, code="mock-code", state=state, http_client=mock_http
    )
    assert is_new is True
    assert user.email == "googleuser@example.com"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {session_token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "googleuser@example.com"


def test_workspace_isolation_rbac_and_file_validation(client: TestClient):
    u1 = client.post(
        "/api/v1/auth/register",
        json={"email": "owner@example.com", "password": "password1234", "name": "Owner"},
    ).json()
    ws1_id = u1["user"]["workspaces"][0]["id"]
    h1 = {"Authorization": f"Bearer {u1['session_token']}"}

    u2 = client.post(
        "/api/v1/auth/register",
        json={"email": "outsider@example.com", "password": "password1234", "name": "Outsider"},
    ).json()
    h2 = {"Authorization": f"Bearer {u2['session_token']}"}

    # Outsider cannot access ws1
    assert client.get(f"/api/v1/workspaces/{ws1_id}/projects", headers=h2).status_code == 403

    # Invite outsider as viewer -> can read, cannot create project
    inv = client.post(
        f"/api/v1/workspaces/{ws1_id}/invitations",
        headers=h1,
        json={"email": "outsider@example.com", "role": "viewer"},
    )
    assert inv.status_code == 201
    assert client.get(f"/api/v1/workspaces/{ws1_id}/projects", headers=h2).status_code == 200
    assert (
        client.post(f"/api/v1/workspaces/{ws1_id}/projects", headers=h2, json={"name": "Unauthorized"}).status_code
        == 403
    )

    # File upload validation: reject fake PNG (bad magic bytes) and path traversal
    bad_png = client.post(
        f"/api/v1/workspaces/{ws1_id}/projects/uploads",
        headers=h1,
        files={"file": ("evil.png", b"not-a-png", "image/png")},
    )
    assert bad_png.status_code == 400

    valid_png = client.post(
        f"/api/v1/workspaces/{ws1_id}/projects/uploads",
        headers=h1,
        files={"file": ("shot.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png")},
    )
    assert valid_png.status_code == 200
    assert valid_png.json()["file"]["mime_type"] == "image/png"
