from __future__ import annotations

import hashlib
import hmac
import json

from fastapi.testclient import TestClient


def _register_and_headers(client: TestClient, email: str):
    res = client.post("/api/v1/auth/register", json={"email": email, "password": "password1234", "name": "Dev"}).json()
    return res["user"]["workspaces"][0]["id"], {"Authorization": f"Bearer {res['session_token']}"}


def test_webhook_hmac_idempotency_and_deduplication(client: TestClient):
    ws_id, headers = _register_and_headers(client, "hooks@example.com")
    proj = client.post(
        f"/api/v1/workspaces/{ws_id}/projects", headers=headers, json={"name": "HookRepo"}
    ).json()["project"]

    integ = client.post(
        f"/api/v1/workspaces/{ws_id}/integrations/connect",
        headers=headers,
        json={"provider": "github", "access_token": "ghp_mocktoken12345", "skip_remote_validation": True},
    ).json()["integration"]

    client.post(
        f"/api/v1/workspaces/{ws_id}/integrations/{integ['id']}/repositories",
        headers=headers,
        json={
            "repositories": [
                {
                    "external_repo_id": "repo-1",
                    "full_name": "dev/hook-repo",
                    "selected": True,
                    "project_id": proj["id"],
                }
            ]
        },
    )

    payload = {
        "repository": {"full_name": "dev/hook-repo"},
        "commits": [
            {
                "id": "abc1234567",
                "message": "fix: resolve race condition in worker queue",
                "timestamp": "2026-12-20T12:00:00Z",
                "url": "https://github.com/dev/hook-repo/commit/abc1234567",
                "author": {"username": "dev"},
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(b"test-github-webhook-secret", raw, hashlib.sha256).hexdigest()

    # Invalid signature rejected
    bad = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={"X-GitHub-Delivery": "deliv-1", "X-GitHub-Event": "push", "X-Hub-Signature-256": "sha256=bad"},
    )
    assert bad.status_code == 401

    # Valid signature processed
    ok = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={"X-GitHub-Delivery": "deliv-1", "X-GitHub-Event": "push", "X-Hub-Signature-256": sig},
    )
    assert ok.status_code == 200
    assert ok.json()["imported"] == 1

    # Duplicate delivery idempotently ignored
    dup = client.post(
        "/api/v1/webhooks/github",
        content=raw,
        headers={"X-GitHub-Delivery": "deliv-1", "X-GitHub-Event": "push", "X-Hub-Signature-256": sig},
    )
    assert dup.status_code == 200
    assert dup.json()["status"] == "duplicate_ignored"


def test_billing_project_entitlement_limit(client: TestClient):
    ws_id, headers = _register_and_headers(client, "billing@example.com")
    # Free plan allows 3 active projects
    for i in range(3):
        r = client.post(f"/api/v1/workspaces/{ws_id}/projects", headers=headers, json={"name": f"Proj {i}"})
        assert r.status_code == 201
    fourth = client.post(f"/api/v1/workspaces/{ws_id}/projects", headers=headers, json={"name": "Proj 4"})
    assert fourth.status_code == 402
