from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models.activities import ActivityEvent, ActivityGroup
from app.models.journal import JournalEntry
from app.models.projects import Project
from app.models.stories import Story, StoryEvent, StoryEvidence, StoryReview, StoryScore
from app.services.activity_service import group_related_activities


def _score_cluster(events: list[ActivityEvent], project: Project | None) -> dict[str, Any]:
    types = {e.event_type for e in events}
    combined_text = " ".join(f"{e.title} {e.description or ''}" for e in events).lower()

    significance = 55.0
    if "release_published" in types or "project_launched" in types:
        significance = 92.0
    elif "pull_request_merged" in types or "milestone_completed" in types:
        significance = 82.0
    elif "feature_completed" in types or "bug_fixed" in types:
        significance = 74.0

    user_impact = 60.0 + (20.0 if any(k in combined_text for k in ("auth", "oauth", "ui", "speed", "latency", "launch", "export", "search")) else 0.0)
    technical_complexity = min(95.0, 50.0 + len(events) * 7.5 + (15.0 if any(k in combined_text for k in ("refactor", "migration", "architecture", "security", "encryption", "webhook", "queue")) else 0.0))
    novelty = 65.0 + (15.0 if "learning_note" in types or "release_published" in types else 0.0)
    learning_value = 60.0 + (25.0 if any(k in combined_text for k in ("fix", "bug", "lesson", "learned", "debug", "retry", "security")) else 0.0)
    relatability = 72.0 if len(events) >= 2 else 58.0
    visual_potential = 75.0 if any(k in combined_text for k in ("ui", "dashboard", "design", "chart", "landing", "theme")) else 55.0
    goal_relevance = 80.0 if project else 65.0
    evidence_quality = min(95.0, 55.0 + sum(10.0 for e in events if e.source_url) + len(events) * 5.0)

    weights = {
        "significance": 0.20,
        "user_impact": 0.16,
        "technical_complexity": 0.12,
        "novelty": 0.08,
        "learning_value": 0.14,
        "relatability": 0.10,
        "visual_potential": 0.05,
        "goal_relevance": 0.05,
        "evidence_quality": 0.10,
    }
    dims = {
        "significance": round(significance, 1),
        "user_impact": round(user_impact, 1),
        "technical_complexity": round(technical_complexity, 1),
        "novelty": round(novelty, 1),
        "learning_value": round(learning_value, 1),
        "relatability": round(relatability, 1),
        "visual_potential": round(visual_potential, 1),
        "goal_relevance": round(goal_relevance, 1),
        "evidence_quality": round(evidence_quality, 1),
    }
    total = round(sum(dims[k] * w for k, w in weights.items()), 1)

    reasons: list[str] = []
    if significance >= 80:
        reasons.append("marks a meaningful shipping milestone")
    if learning_value >= 80:
        reasons.append("contains concrete debugging or engineering lessons")
    if user_impact >= 75:
        reasons.append("delivers clear user-facing value")
    if evidence_quality >= 75:
        reasons.append(f"backed by {len(events)} verified activity records")
    if not reasons:
        reasons.append(f"groups {len(events)} related development events into a coherent update")

    explanation = (
        f"Recommended (heuristic score {total}/100 — not a guarantee of audience reach) because it "
        + ", ".join(reasons)
        + "."
    )
    confidence = "high" if evidence_quality >= 75 and len(events) >= 2 else "medium"
    return {"dimensions": dims, "total": total, "explanation": explanation, "confidence": confidence}


def _recommended_angle_and_formats(events: list[ActivityEvent]) -> tuple[str, str, list[str]]:
    types = {e.event_type for e in events}
    if "release_published" in types or "project_launched" in types:
        return (
            "Milestone & launch story: what shipped and why it matters",
            "x_thread",
            ["x_thread", "linkedin_post", "changelog", "launch_announcement"],
        )
    if "bug_fixed" in types:
        return (
            "Problem → debugging journey → concrete fix and takeaway",
            "x_post",
            ["x_post", "devto_article", "linkedin_post"],
        )
    if "pull_request_merged" in types or "feature_completed" in types:
        return (
            "Behind-the-scenes feature build & architectural trade-offs",
            "linkedin_post",
            ["linkedin_post", "x_post", "product_update"],
        )
    return (
        "Build-in-public progress update grounded in recent work",
        "x_post",
        ["x_post", "linkedin_post", "newsletter"],
    )


def discover_stories(
    db: Session,
    workspace_id: str,
    project_id: str | None = None,
) -> list[Story]:
    # Group any ungrouped events first
    group_related_activities(db, workspace_id, project_id=project_id)

    group_query = select(ActivityGroup).where(ActivityGroup.workspace_id == workspace_id)
    if project_id:
        group_query = group_query.where(ActivityGroup.project_id == project_id)
    groups = db.scalars(group_query.order_by(ActivityGroup.created_at.desc())).all()

    discovered: list[Story] = []
    for group in groups:
        events = db.scalars(
            select(ActivityEvent)
            .where(ActivityEvent.group_id == group.id, ActivityEvent.deleted_at.is_(None))
            .order_by(ActivityEvent.event_timestamp.asc())
        ).all()
        if not events:
            continue

        # Avoid duplicating a story if all events are already attached to a story
        existing_link = db.scalar(select(StoryEvent).where(StoryEvent.activity_id == events[0].id))
        if existing_link:
            continue

        project = db.get(Project, group.project_id) if group.project_id else None
        scoring = _score_cluster(events, project)
        angle, primary_platform, formats = _recommended_angle_and_formats(events)

        confirmed_facts = [
            f"[{e.event_type}] {e.title}" + (f" ({e.source_url})" if e.source_url else "")
            for e in events
        ]
        summary_prefix = f"In {project.name}, " if project else ""
        summary = (
            f"{summary_prefix}{len(events)} related development event(s) culminated in: {group.title}. "
            f"All claims below are grounded strictly in captured activity records."
        )
        ai_interpretation = (
            f"Suggested narrative angle: {angle}. If you have verified benchmarks or user feedback, "
            f"add them in User Context before generating drafts — BuildWitness will never invent metrics."
        )

        story = Story(
            workspace_id=workspace_id,
            project_id=group.project_id,
            title=group.title[:300],
            summary=summary,
            confirmed_facts=confirmed_facts,
            ai_interpretation=ai_interpretation,
            potential_audience="Developers, indie hackers, and technical founders",
            narrative_angle=angle,
            recommended_platform=primary_platform,
            recommended_formats=formats,
            score=scoring["total"],
            score_explanation=scoring["explanation"],
            confidence_level=scoring["confidence"],
            status="candidate",
            is_private=True,
        )
        db.add(story)
        db.flush()

        dims = scoring["dimensions"]
        db.add(
            StoryScore(
                story_id=story.id,
                total_score=scoring["total"],
                explanation=scoring["explanation"],
                **dims,
            )
        )
        for ev in events:
            db.add(StoryEvent(story_id=story.id, activity_id=ev.id))
            db.add(
                StoryEvidence(
                    story_id=story.id,
                    evidence_kind="confirmed_fact",
                    label=ev.title[:240],
                    url=ev.source_url,
                    details=ev.description,
                )
            )
        discovered.append(story)

    db.commit()
    return discovered


def review_story(
    db: Session,
    workspace_id: str,
    story_id: str,
    reviewer_id: str,
    decision: str,
    notes: str | None = None,
) -> Story:
    if decision not in ("approved", "rejected"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Decision must be 'approved' or 'rejected'")
    story = db.scalar(
        select(Story).where(Story.id == story_id, Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
    )
    if not story:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    story.status = decision
    db.add(StoryReview(story_id=story.id, reviewer_id=reviewer_id, decision=decision, notes=notes))
    db.commit()
    db.refresh(story)
    return story


def convert_story_to_journal(db: Session, workspace_id: str, story_id: str, author_id: str) -> JournalEntry:
    story = db.scalar(
        select(Story).where(Story.id == story_id, Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
    )
    if not story:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    facts_md = "\n".join(f"- {fact}" for fact in (story.confirmed_facts or []))
    body = f"## Summary\n\n{story.summary}\n\n## Confirmed Activity\n\n{facts_md}"
    if story.user_context:
        body += f"\n\n## Builder Notes\n\n{story.user_context}"
    entry = JournalEntry(
        workspace_id=workspace_id,
        project_id=story.project_id,
        author_id=author_id,
        story_id=story.id,
        title=story.title,
        body_markdown=body,
        entry_type="milestone",
        entry_date=utcnow().date(),
        visibility="private",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
