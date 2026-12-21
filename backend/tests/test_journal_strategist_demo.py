from __future__ import annotations

from fastapi.testclient import TestClient


def test_demo_seed_journal_strategist_search_and_undo_import(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "demo@buildwitness.dev", "password": "Password1234!", "name": "Demo Tester"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['session_token']}"}

    # Seed isolated demo workspace
    demo = client.post("/api/v1/workspaces/demo/seed", headers=headers).json()
    assert demo["is_demo"] is True
    ws_id = demo["workspace_id"]
    pub_slug = demo["public_page_slug"]

    # Public demo page works unauthenticated
    pub = client.get(f"/api/v1/public/pages/{pub_slug}")
    assert pub.status_code == 200
    assert "PulseAPI" in pub.json()["page"]["headline"]

    # Overview returns populated summary
    ov = client.get(f"/api/v1/workspaces/{ws_id}/overview", headers=headers).json()
    assert ov["summary"]["projects_count"] >= 1
    assert ov["summary"]["stories_count"] >= 1

    # Search finds PulseAPI across modules
    srch = client.get(f"/api/v1/workspaces/{ws_id}/search?q=PulseAPI", headers=headers).json()
    assert len(srch["results"]["projects"]) >= 1

    # Journal summary & export
    jsum = client.post(f"/api/v1/workspaces/{ws_id}/journal/generate-summary?period=weekly", headers=headers)
    assert jsum.status_code == 201
    jexp = client.get(f"/api/v1/workspaces/{ws_id}/journal/export", headers=headers).json()
    assert jexp["count"] >= 2

    # AI Strategist conversation + convert to draft
    conv = client.post(
        f"/api/v1/workspaces/{ws_id}/strategist/conversations",
        headers=headers,
        json={"title": "Weekly Plan"},
    ).json()["conversation"]
    reply = client.post(
        f"/api/v1/workspaces/{ws_id}/strategist/conversations/{conv['id']}/messages",
        headers=headers,
        json={"content": "What should I post about today?"},
    ).json()["message"]
    assert len(reply["sources"]) >= 1
    to_draft = client.post(
        f"/api/v1/workspaces/{ws_id}/strategist/messages/{reply['id']}/to-draft", headers=headers
    )
    assert to_draft.status_code == 201

    # Analytics CSV import + undo
    csv_text = "date,platform,title,impressions,likes,comments,clicks\n2026-12-19,linkedin_post,Undo Test Post,900,30,5,10\n"
    imp = client.post(
        f"/api/v1/workspaces/{ws_id}/analytics/import/confirm",
        headers=headers,
        json={"filename": "undo.csv", "csv_text": csv_text},
    ).json()["import"]
    assert imp["rows_imported"] == 1
    undone = client.post(
        f"/api/v1/workspaces/{ws_id}/analytics/imports/{imp['id']}/undo", headers=headers
    ).json()["import"]
    assert undone["status"] == "undone"

    # Reset demo workspace
    reset = client.post("/api/v1/workspaces/demo/seed?reset=true", headers=headers).json()
    assert reset["already_seeded"] is False
