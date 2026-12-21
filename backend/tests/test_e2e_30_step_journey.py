from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from fastapi.testclient import TestClient

from app.services import auth_service


def test_complete_30_step_end_to_end_journey(client: TestClient, db_session):
    """Covers all 30 end-to-end steps from Section 32 of the BuildWitness specification."""

    # 1. Register a user
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "founder@buildwitness.dev", "password": "StrongPassword!1", "name": "Ambrose Builder"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['session_token']}"}

    # 2. Sign in with Google using a mocked OAuth provider
    state = client.get("/api/v1/auth/google/authorize").json()["state"]

    def google_mock(request: httpx.Request) -> httpx.Response:
        if "token" in str(request.url):
            return httpx.Response(200, json={"access_token": "mock-google-token"})
        return httpx.Response(
            200,
            json={
                "sub": "g-founder-1",
                "email": "founder@buildwitness.dev",
                "name": "Ambrose Builder",
                "email_verified": True,
            },
        )

    _, google_token, _ = auth_service.complete_google_oauth(
        db_session, code="auth-code", state=state, http_client=httpx.Client(transport=httpx.MockTransport(google_mock))
    )
    headers = {"Authorization": f"Bearer {google_token}"}

    # 3. Complete onboarding
    ob = client.post(
        "/api/v1/auth/onboarding",
        headers=headers,
        json={
            "step": 7,
            "completed": True,
            "creator_type": "founder",
            "goals": ["Grow an audience", "Document development progress"],
            "preferred_platforms": ["x_post", "linkedin_post"],
            "writing_preferences": {"tone": "authentic_technical"},
        },
    )
    assert ob.status_code == 200
    assert ob.json()["user"]["profile"]["onboarding_completed"] is True

    # 4. Create a workspace
    ws = client.post(
        "/api/v1/workspaces",
        headers=headers,
        json={"name": "BuildWitness Labs", "description": "Main product workspace"},
    ).json()["workspace"]
    ws_id = ws["id"]

    # 5. Create a project
    proj = client.post(
        f"/api/v1/workspaces/{ws_id}/projects",
        headers=headers,
        json={
            "name": "TraceFlow",
            "description": "Open-source distributed tracing dashboard",
            "repository_url": "https://github.com/ambrose/traceflow-private",
            "technologies": ["Python", "FastAPI", "Next.js"],
            "visibility": "private",
            "tags": ["observability"],
        },
    ).json()["project"]
    proj_id = proj["id"]

    # 6. Connect a mocked GitHub integration
    integ = client.post(
        f"/api/v1/workspaces/{ws_id}/integrations/connect",
        headers=headers,
        json={
            "provider": "github",
            "access_token": "ghp_mock_secret_token",
            "account_name": "ambrose",
            "skip_remote_validation": True,
        },
    ).json()["integration"]

    # 7. Synchronize sample repository activity
    now = datetime.now(timezone.utc)
    sync = client.post(
        f"/api/v1/workspaces/{ws_id}/integrations/{integ['id']}/sync",
        headers=headers,
        json={
            "project_id": proj_id,
            "sample_events": [
                {
                    "external_id": "c-101",
                    "event_type": "code_commit",
                    "title": "fix: eliminate N+1 query in trace timeline loader",
                    "description": "Added eager joins and composite index.",
                    "event_timestamp": (now - timedelta(hours=4)).isoformat(),
                    "source_url": "https://github.com/ambrose/traceflow-private/commit/c101",
                    "related_entity": "ambrose/traceflow#12",
                },
                {
                    "external_id": "pr-12",
                    "event_type": "pull_request_merged",
                    "title": "PR #12: Composite index & batch span loader",
                    "description": "Merged after verifying load test suite.",
                    "event_timestamp": (now - timedelta(hours=2)).isoformat(),
                    "source_url": "https://github.com/ambrose/traceflow-private/pull/12",
                    "related_entity": "ambrose/traceflow#12",
                },
                {
                    "external_id": "rel-1",
                    "event_type": "release_published",
                    "title": "Released v1.0.0 — Fast Trace Timeline",
                    "description": "First stable milestone.",
                    "event_timestamp": (now - timedelta(hours=1)).isoformat(),
                    "source_url": "https://github.com/ambrose/traceflow-private/releases/tag/v1.0.0",
                    "related_entity": "ambrose/traceflow#12",
                },
            ],
        },
    )
    assert sync.status_code == 200
    assert sync.json()["sync"]["records_imported"] == 3

    # 8. View normalized activity
    acts = client.get(f"/api/v1/workspaces/{ws_id}/activities", headers=headers).json()["activities"]
    assert len(acts) == 3

    # 9. Discover a story
    disc = client.post(f"/api/v1/workspaces/{ws_id}/stories/discover?project_id={proj_id}", headers=headers).json()
    assert disc["discovered_count"] >= 1
    story = disc["stories"][0]
    story_id = story["id"]
    assert story["score"] > 0

    # 10. Review and approve it (and make it non-private for public page later)
    approved = client.post(
        f"/api/v1/workspaces/{ws_id}/stories/{story_id}/review",
        headers=headers,
        json={"decision": "approved", "notes": "Great milestone story"},
    )
    assert approved.status_code == 200
    assert approved.json()["story"]["status"] == "approved"
    client.patch(
        f"/api/v1/workspaces/{ws_id}/stories/{story_id}",
        headers=headers,
        json={"is_private": False},
    )

    # 11. Generate an X post
    x_gen = client.post(
        f"/api/v1/workspaces/{ws_id}/content/generate",
        headers=headers,
        json={"platform": "x_post", "mode": "problem_and_solution", "project_id": proj_id, "story_id": story_id},
    )
    assert x_gen.status_code == 201
    draft_id = x_gen.json()["draft"]["id"]
    assert len(x_gen.json()["draft"]["body"]) <= 280

    # 12 & 13. Edit the post and save a new version
    edited = client.patch(
        f"/api/v1/workspaces/{ws_id}/content/drafts/{draft_id}",
        headers=headers,
        json={"body": "Shipped TraceFlow v1.0.0 after fixing an N+1 query in our span loader.", "change_note": "Tightened hook"},
    )
    assert edited.status_code == 200
    assert edited.json()["draft"]["current_version"] == 2
    versions = client.get(f"/api/v1/workspaces/{ws_id}/content/drafts/{draft_id}/versions", headers=headers).json()["versions"]
    assert len(versions) == 2

    # 14. Generate a LinkedIn variation
    li_gen = client.post(
        f"/api/v1/workspaces/{ws_id}/content/generate",
        headers=headers,
        json={"platform": "linkedin_post", "mode": "technical_storytelling", "project_id": proj_id, "story_id": story_id},
    )
    assert li_gen.status_code == 201

    # 15, 16, 17. Create voice profile, add writing sample, generate content with profile
    vp = client.post(
        f"/api/v1/workspaces/{ws_id}/voice-profiles",
        headers=headers,
        json={"name": "Founder Direct", "preferred_phrases": ["Build log:"], "avoided_words": ["revolutionary"]},
    ).json()["voice_profile"]
    sample = client.post(
        f"/api/v1/workspaces/{ws_id}/voice-profiles/{vp['id']}/samples",
        headers=headers,
        json={"title": "Sample", "platform": "x_post", "content": "Build log: cut query count from 40 to 2 with one index."},
    )
    assert sample.status_code == 201
    voiced_gen = client.post(
        f"/api/v1/workspaces/{ws_id}/content/generate",
        headers=headers,
        json={"platform": "x_post", "project_id": proj_id, "story_id": story_id, "voice_profile_id": vp["id"]},
    )
    assert voiced_gen.status_code == 201
    assert "Build log:" in voiced_gen.json()["draft"]["body"]

    # 18. Approve & schedule draft
    assert client.post(f"/api/v1/workspaces/{ws_id}/content/drafts/{draft_id}/approve", headers=headers).status_code == 200
    sched = client.post(
        f"/api/v1/workspaces/{ws_id}/publishing/schedule",
        headers=headers,
        json={
            "draft_id": draft_id,
            "platform": "x_post",
            "scheduled_for": (now + timedelta(hours=2)).isoformat(),
            "timezone": "UTC",
        },
    ).json()["scheduled_post"]

    # 19. Simulate publishing failure
    fail = client.post(
        f"/api/v1/workspaces/{ws_id}/publishing/scheduled/{sched['id']}/execute",
        headers=headers,
        json={"simulate_failure": True},
    ).json()
    assert fail["scheduled_post"]["status"] == "failed"

    # 20 & 21. Retry safely and simulate successful publication
    ok_pub = client.post(
        f"/api/v1/workspaces/{ws_id}/publishing/scheduled/{sched['id']}/execute",
        headers=headers,
        json={"simulate_failure": False, "published_url": "https://x.com/ambrose/status/12345", "confirmation_source": "provider_confirmed"},
    ).json()
    assert ok_pub["scheduled_post"]["status"] == "published"
    assert ok_pub["attempt"]["retry_count"] == 1
    assert ok_pub["published_post"]["published_url"] == "https://x.com/ambrose/status/12345"

    # 22 & 23. Import sample analytics CSV and view dashboard
    csv_data = "date,platform,title,impressions,likes,comments,reposts,clicks\n2026-12-20,x_post,TraceFlow v1.0.0,1500,60,12,18,30\n"
    prev = client.post(f"/api/v1/workspaces/{ws_id}/analytics/import/preview", headers=headers, json={"csv_text": csv_data})
    assert prev.status_code == 200
    assert prev.json()["total_rows"] == 1
    conf = client.post(
        f"/api/v1/workspaces/{ws_id}/analytics/import/confirm",
        headers=headers,
        json={"filename": "x_export.csv", "csv_text": csv_data, "project_id": proj_id},
    )
    assert conf.status_code == 201
    dash = client.get(f"/api/v1/workspaces/{ws_id}/analytics/dashboard", headers=headers).json()
    assert dash["has_data"] is True
    assert dash["totals"]["impressions"] == 1500

    # 24 & 25. Create public project page and verify private repository URL is NOT exposed
    page = client.post(
        f"/api/v1/workspaces/{ws_id}/public-pages",
        headers=headers,
        json={
            "project_id": proj_id,
            "slug": "traceflow-journey",
            "headline": "TraceFlow Public Journey",
            "is_published": True,
            "show_repository_link": True,  # project is private, so repo URL must STILL be hidden!
            "public_story_ids": [story_id],
        },
    )
    assert page.status_code == 201
    pub_view = client.get("/api/v1/public/pages/traceflow-journey")
    assert pub_view.status_code == 200
    assert pub_view.json()["page"]["project"]["repository_url"] is None
    assert len(pub_view.json()["page"]["stories"]) == 1

    # 26 & 27. Invite another workspace member and verify role permissions
    member_reg = client.post(
        "/api/v1/auth/register",
        json={"email": "teammate@buildwitness.dev", "password": "StrongPassword!1", "name": "Teammate"},
    ).json()
    member_headers = {"Authorization": f"Bearer {member_reg['session_token']}"}
    client.post(
        f"/api/v1/workspaces/{ws_id}/invitations",
        headers=headers,
        json={"email": "teammate@buildwitness.dev", "role": "viewer"},
    )
    assert client.get(f"/api/v1/workspaces/{ws_id}/stories", headers=member_headers).status_code == 200
    assert client.post(f"/api/v1/workspaces/{ws_id}/stories/discover", headers=member_headers).status_code == 403

    # 28. Disconnect integration
    disc_res = client.delete(f"/api/v1/workspaces/{ws_id}/integrations/{integ['id']}", headers=headers)
    assert disc_res.status_code == 200

    # 29. Export user data
    exported = client.get("/api/v1/auth/export", headers=headers)
    assert exported.status_code == 200
    assert exported.json()["activities_count"] == 3

    # 30. Delete account and verify deletion rules
    deleted = client.delete("/api/v1/auth/account", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
