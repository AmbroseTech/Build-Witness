from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.integrations.adapters import NormalizedRawEvent
from app.models.analytics import AnalyticsRecord
from app.models.billing import Subscription
from app.models.content import ContentDraft, ContentVersion, VoiceProfile, WritingSample
from app.models.identity import User
from app.models.journal import JournalEntry
from app.models.projects import Project, ProjectMilestone, ProjectTag
from app.models.public_pages import PublicMilestone, PublicProjectPage, PublicStory
from app.models.publishing import PublishedPost, ScheduledPost
from app.models.stories import Story
from app.models.teams import TeamNotification
from app.models.workspaces import Workspace, WorkspaceMember, WorkspaceSetting
from app.services.activity_service import ingest_normalized_events
from app.services.ai_service import analyze_writing_samples, check_content_authenticity, generate_content
from app.services.auth_service import ensure_default_plans
from app.services.story_service import discover_stories


def seed_demo_workspace(db: Session, user: User, reset: bool = False) -> dict[str, Any]:
    plans = ensure_default_plans(db)
    demo_slug = f"demo-{user.id[:8]}"
    existing = db.scalar(select(Workspace).where(Workspace.slug == demo_slug))

    if existing and reset:
        for old_page in db.scalars(select(PublicProjectPage).where(PublicProjectPage.workspace_id == existing.id)).all():
            db.delete(old_page)
        db.delete(existing)
        db.commit()
        existing = None

    if existing:
        page = db.scalar(select(PublicProjectPage).where(PublicProjectPage.workspace_id == existing.id))
        return {
            "workspace_id": existing.id,
            "workspace_name": existing.name,
            "is_demo": True,
            "public_page_slug": page.slug if page else None,
            "already_seeded": True,
        }

    ws = Workspace(
        name="[DEMO] PulseAPI Build-in-Public",
        slug=demo_slug,
        description="Isolated demo workspace with clearly labeled sample data. Never mixed with your real projects.",
        owner_id=user.id,
        is_demo=True,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(WorkspaceSetting(workspace_id=ws.id))
    db.add(Subscription(workspace_id=ws.id, plan_id=plans["creator"].id, provider="none", status="active"))

    project = Project(
        workspace_id=ws.id,
        name="PulseAPI (Demo)",
        slug="pulse-api-demo",
        description="Lightweight API latency & webhook observability toolkit built in public for indie SaaS teams.",
        website_url="https://pulseapi.example.dev",
        repository_url="https://github.com/buildwitness-demo/pulse-api",
        category="developer_tools",
        technologies=["Python", "FastAPI", "Next.js", "PostgreSQL", "Redis"],
        status="in_development",
        visibility="public",
        start_date=date.today() - timedelta(days=28),
        target_launch_date=date.today() + timedelta(days=14),
        goals=["Grow developer audience", "Document technical decisions", "Find beta testers"],
    )
    db.add(project)
    db.flush()
    for tag in ("devtools", "observability", "build-in-public"):
        db.add(ProjectTag(project_id=project.id, name=tag))

    m1 = ProjectMilestone(
        project_id=project.id,
        title="v0.4 Webhook Replay Protection & HMAC Verification",
        description="Shipped constant-time signature validation and idempotent delivery tracking.",
        status="completed",
        due_date=date.today() - timedelta(days=4),
        completed_at=utcnow() - timedelta(days=4),
    )
    m2 = ProjectMilestone(
        project_id=project.id,
        title="v0.5 Live Latency Histogram & Alert Rules",
        description="Added P95 latency rollups and Slack webhook notifications.",
        status="in_progress",
        due_date=date.today() + timedelta(days=7),
    )
    db.add_all([m1, m2])
    db.flush()

    now = utcnow()
    sample_events = [
        NormalizedRawEvent(
            external_id="demo-commit-1",
            event_type="code_commit",
            title="fix: prevent duplicate webhook ingestion under concurrent retries",
            description="Added unique constraint on (provider, delivery_id) and constant-time HMAC-SHA256 verification.",
            actor="builder-demo",
            event_timestamp=now - timedelta(days=3, hours=4),
            source_url="https://github.com/buildwitness-demo/pulse-api/commit/a1b2c3d",
            related_entity="buildwitness-demo/pulse-api#42",
            metadata={"demo": True},
            evidence=[{"type": "commit_sha", "label": "Commit a1b2c3d", "url": "https://github.com/buildwitness-demo/pulse-api/commit/a1b2c3d"}],
        ),
        NormalizedRawEvent(
            external_id="demo-pr-42",
            event_type="pull_request_merged",
            title="PR #42: Idempotent webhook pipeline + exponential backoff worker",
            description="Moved webhook processing out of HTTP handlers into a dedicated Celery queue with retry backoff.",
            actor="builder-demo",
            event_timestamp=now - timedelta(days=3),
            source_url="https://github.com/buildwitness-demo/pulse-api/pull/42",
            related_entity="buildwitness-demo/pulse-api#42",
            metadata={"demo": True},
            evidence=[{"type": "pr_link", "label": "PR #42", "url": "https://github.com/buildwitness-demo/pulse-api/pull/42"}],
        ),
        NormalizedRawEvent(
            external_id="demo-rel-04",
            event_type="release_published",
            title="Released v0.4.0 — Reliable Webhook Ingestion",
            description="Includes HMAC signature verification, replay protection, and structured request IDs.",
            actor="builder-demo",
            event_timestamp=now - timedelta(days=2),
            source_url="https://github.com/buildwitness-demo/pulse-api/releases/tag/v0.4.0",
            related_entity="buildwitness-demo/pulse-api@v0.4.0",
            metadata={"demo": True},
            evidence=[{"type": "release", "label": "Release v0.4.0", "url": "https://github.com/buildwitness-demo/pulse-api/releases/tag/v0.4.0"}],
        ),
        NormalizedRawEvent(
            external_id="demo-commit-2",
            event_type="feature_completed",
            title="feat: add PostgreSQL connection pooling and P95 latency rollup query",
            description="Replaced per-request full scans with indexed time-bucket queries for the dashboard.",
            actor="builder-demo",
            event_timestamp=now - timedelta(hours=14),
            source_url="https://github.com/buildwitness-demo/pulse-api/commit/e4f5g6h",
            related_entity="buildwitness-demo/pulse-api#48",
            metadata={"demo": True},
        ),
    ]
    ingest_normalized_events(db, ws.id, project.id, "github", sample_events, visibility="public")
    stories = discover_stories(db, ws.id, project_id=project.id)
    if stories:
        stories[0].status = "approved"
        stories[0].is_private = False
        stories[0].user_context = "We caught duplicate webhook bursts during load testing before inviting beta users."
        db.flush()

    voice = VoiceProfile(
        workspace_id=ws.id,
        user_id=user.id,
        name="Builder Technical Voice (Demo)",
        style_description="Direct, concrete engineering storytelling grounded in real commits and trade-offs.",
        preferred_tone="authentic_technical",
        sentence_length="medium",
        humor_level="subtle",
        technical_depth="balanced",
        formality="conversational",
        preferred_phrases=["Today in the repo:"],
        avoided_words=["game-changer", "revolutionary"],
    )
    db.add(voice)
    db.flush()
    sample = WritingSample(
        voice_profile_id=voice.id,
        title="Sample X Update",
        platform="x_post",
        content="Today in the repo: fixed a subtle race condition in webhook retries by adding a unique delivery_id constraint. Small schema guards beat defensive app code every time.",
    )
    db.add(sample)
    db.flush()
    voice.inferred_analysis = analyze_writing_samples([sample])

    target_story = stories[0] if stories else None
    x_body, _, _ = generate_content(
        db, ws.id, user.id, "x_post", "problem_and_solution", "authentic_technical", "short", project, target_story, voice
    )
    li_body, _, _ = generate_content(
        db, ws.id, user.id, "linkedin_post", "technical_storytelling", "authentic_technical", "medium", project, target_story, voice
    )
    ev_refs = [{"label": "PR #42", "url": "https://github.com/buildwitness-demo/pulse-api/pull/42"}]
    d1 = ContentDraft(
        workspace_id=ws.id,
        project_id=project.id,
        story_id=target_story.id if target_story else None,
        voice_profile_id=voice.id,
        author_id=user.id,
        title="[DEMO] Fixing duplicate webhook bursts in PulseAPI",
        body=x_body,
        platform="x_post",
        mode="problem_and_solution",
        tone="authentic_technical",
        status="approved",
        evidence_refs=ev_refs,
        quality_report=check_content_authenticity(x_body, ev_refs),
    )
    d2 = ContentDraft(
        workspace_id=ws.id,
        project_id=project.id,
        story_id=target_story.id if target_story else None,
        voice_profile_id=voice.id,
        author_id=user.id,
        title="[DEMO] Why we moved webhook ingestion to a dedicated Celery queue",
        body=li_body,
        platform="linkedin_post",
        mode="technical_storytelling",
        tone="authentic_technical",
        status="draft",
        evidence_refs=ev_refs,
        quality_report=check_content_authenticity(li_body, ev_refs),
    )
    db.add_all([d1, d2])
    db.flush()
    db.add(ContentVersion(draft_id=d1.id, version_number=1, title=d1.title, body=d1.body, created_by=user.id, change_note="Initial demo draft"))
    db.add(ContentVersion(draft_id=d2.id, version_number=1, title=d2.title, body=d2.body, created_by=user.id, change_note="Initial demo draft"))

    db.add(
        ScheduledPost(
            workspace_id=ws.id,
            draft_id=d1.id,
            platform="x_post",
            scheduled_for=now + timedelta(days=1),
            timezone="UTC",
            status="scheduled",
            idempotency_key=f"demo-sched-{ws.id}",
            approved_by=user.id,
        )
    )
    db.add(
        PublishedPost(
            workspace_id=ws.id,
            project_id=project.id,
            draft_id=d1.id,
            platform="x_post",
            title="[DEMO] Released PulseAPI v0.4.0",
            body=x_body,
            published_url="https://x.com/example/status/1",
            confirmation_source="user_confirmed",
            published_at=now - timedelta(days=2),
        )
    )

    db.add(
        JournalEntry(
            workspace_id=ws.id,
            project_id=project.id,
            author_id=user.id,
            story_id=target_story.id if target_story else None,
            title="[DEMO] Week 4 Build Log — Hardening Webhooks",
            body_markdown="## What Shipped\n- Constant-time HMAC-SHA256 webhook verification\n- Unique delivery ID deduplication\n- Dedicated Celery integration queue\n\n## Lesson Learned\nDatabase-level idempotency constraints catch concurrent retries cleanly.",
            entry_type="weekly_summary",
            entry_date=date.today() - timedelta(days=1),
            visibility="public",
        )
    )

    # Sample CSV-sourced analytics clearly marked as demo/manual_csv
    demo_metrics = [
        (date.today() - timedelta(days=10), "x_post", "[DEMO] Why we built PulseAPI", 1240, 48, 9, 14, 22),
        (date.today() - timedelta(days=7), "linkedin_post", "[DEMO] Postgres indexing lesson", 2180, 74, 18, 11, 39),
        (date.today() - timedelta(days=4), "devto_article", "[DEMO] Designing idempotent webhooks", 3420, 112, 24, 19, 85),
        (date.today() - timedelta(days=2), "x_thread", "[DEMO] Released v0.4.0 walkthrough", 1890, 67, 15, 21, 31),
    ]
    for mdate, plat, title, imp, likes, comments, reposts, clicks in demo_metrics:
        er = round(((likes + comments + reposts + clicks) / imp) * 100.0, 2)
        db.add(
            AnalyticsRecord(
                workspace_id=ws.id,
                project_id=project.id,
                platform=plat,
                content_type=plat,
                post_title=title,
                metric_date=mdate,
                metric_source="manual_csv",
                dedup_key=f"demo-{ws.id}-{mdate.isoformat()}-{plat}",
                impressions=imp,
                reach=imp,
                likes=likes,
                comments=comments,
                reposts=reposts,
                clicks=clicks,
                engagement_rate=er,
            )
        )

    # Public project journey page
    pub_slug = f"demo-pulse-api-{user.id[:6]}"
    page = PublicProjectPage(
        workspace_id=ws.id,
        project_id=project.id,
        slug=pub_slug,
        headline="PulseAPI — Building Developer Observability in Public (Demo)",
        description="Follow our transparent engineering journey, milestones, and verified build stories.",
        is_published=True,
        show_repository_link=True,
        show_tech_stack=True,
        show_milestones=True,
        seo_title="PulseAPI Build Journey | BuildWitness Demo",
        seo_description="Live sample public project journey page powered by BuildWitness.",
    )
    db.add(page)
    db.flush()
    db.add(PublicMilestone(page_id=page.id, milestone_id=m1.id, visible=True))
    db.add(PublicMilestone(page_id=page.id, milestone_id=m2.id, visible=True))
    if target_story:
        db.add(PublicStory(page_id=page.id, story_id=target_story.id, visible=True))

    db.add(
        TeamNotification(
            workspace_id=ws.id,
            user_id=user.id,
            category="story_discovery",
            title="New demo story discovered in PulseAPI",
            message="3 GitHub events were grouped into a high-scoring story candidate ready for review.",
            link_url="/stories",
        )
    )
    db.commit()
    return {
        "workspace_id": ws.id,
        "workspace_name": ws.name,
        "is_demo": True,
        "public_page_slug": page.slug,
        "already_seeded": False,
    }
