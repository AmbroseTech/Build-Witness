from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activities import ActivityEvent
from app.models.billing import Subscription, SubscriptionPlan
from app.models.content import ContentDraft
from app.models.projects import Project, ProjectMilestone, ProjectSetting, ProjectTag
from app.models.publishing import PublishedPost
from app.models.stories import Story
from app.services.auth_service import _slugify
from app.services.workspace_service import record_audit_log


def check_project_entitlement(db: Session, workspace_id: str) -> None:
    sub = db.scalar(select(Subscription).where(Subscription.workspace_id == workspace_id))
    if not sub:
        return
    plan = db.get(SubscriptionPlan, sub.plan_id)
    if not plan:
        return
    active_count = db.scalar(
        select(func.count(Project.id)).where(
            Project.workspace_id == workspace_id,
            Project.deleted_at.is_(None),
            Project.status != "archived",
        )
    ) or 0
    if active_count >= plan.max_projects:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Plan '{plan.name}' allows up to {plan.max_projects} active projects. Archive a project or upgrade your plan.",
        )


def create_project(db: Session, workspace_id: str, actor_id: str, data: dict[str, Any]) -> Project:
    check_project_entitlement(db, workspace_id)
    slug = _slugify(data["name"])
    tags = data.pop("tags", []) or []
    project = Project(workspace_id=workspace_id, slug=slug, **data)
    db.add(project)
    db.flush()
    db.add(ProjectSetting(project_id=project.id))
    for tag in set(t.strip().lower() for t in tags if t and t.strip()):
        db.add(ProjectTag(project_id=project.id, name=tag[:64]))
    record_audit_log(db, workspace_id, actor_id, "project.created", "project", project.id, {"name": project.name})
    db.commit()
    db.refresh(project)
    return project


def get_project_dashboard(db: Session, workspace_id: str, project_id: str) -> dict[str, Any]:
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.workspace_id == workspace_id,
            Project.deleted_at.is_(None),
        )
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    recent_activities = db.scalars(
        select(ActivityEvent)
        .where(
            ActivityEvent.workspace_id == workspace_id,
            ActivityEvent.project_id == project_id,
            ActivityEvent.deleted_at.is_(None),
        )
        .order_by(ActivityEvent.event_timestamp.desc())
        .limit(25)
    ).all()

    milestones = db.scalars(
        select(ProjectMilestone)
        .where(ProjectMilestone.project_id == project_id)
        .order_by(ProjectMilestone.created_at.desc())
    ).all()

    stories = db.scalars(
        select(Story)
        .where(Story.workspace_id == workspace_id, Story.project_id == project_id, Story.deleted_at.is_(None))
        .order_by(Story.score.desc())
        .limit(10)
    ).all()

    drafts_count = db.scalar(
        select(func.count(ContentDraft.id)).where(
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.project_id == project_id,
            ContentDraft.deleted_at.is_(None),
        )
    ) or 0

    published_count = db.scalar(
        select(func.count(PublishedPost.id)).where(
            PublishedPost.workspace_id == workspace_id,
            PublishedPost.project_id == project_id,
        )
    ) or 0

    tags = [t.name for t in db.scalars(select(ProjectTag).where(ProjectTag.project_id == project_id)).all()]

    return {
        "project": {
            "id": project.id,
            "workspace_id": project.workspace_id,
            "name": project.name,
            "slug": project.slug,
            "description": project.description,
            "logo_url": project.logo_url,
            "website_url": project.website_url,
            "repository_url": project.repository_url,
            "category": project.category,
            "technologies": project.technologies,
            "status": project.status,
            "visibility": project.visibility,
            "start_date": project.start_date.isoformat() if project.start_date else None,
            "target_launch_date": project.target_launch_date.isoformat() if project.target_launch_date else None,
            "goals": project.goals,
            "tags": tags,
        },
        "counts": {
            "activities": len(recent_activities),
            "commits": sum(1 for a in recent_activities if a.event_type == "code_commit"),
            "pull_requests": sum(1 for a in recent_activities if a.event_type in ("pull_request_opened", "pull_request_merged")),
            "issues": sum(1 for a in recent_activities if a.event_type in ("issue_created", "issue_resolved")),
            "releases": sum(1 for a in recent_activities if a.event_type == "release_published"),
            "stories": len(stories),
            "drafts": drafts_count,
            "published": published_count,
        },
        "milestones": [
            {
                "id": m.id,
                "title": m.title,
                "description": m.description,
                "status": m.status,
                "due_date": m.due_date.isoformat() if m.due_date else None,
                "completed_at": m.completed_at.isoformat() if m.completed_at else None,
            }
            for m in milestones
        ],
        "recent_activities": [
            {
                "id": a.id,
                "event_type": a.event_type,
                "title": a.title,
                "description": a.description,
                "actor": a.actor,
                "source_integration": a.source_integration,
                "source_url": a.source_url,
                "event_timestamp": a.event_timestamp.isoformat(),
            }
            for a in recent_activities[:10]
        ],
        "stories": [
            {
                "id": s.id,
                "title": s.title,
                "summary": s.summary,
                "score": s.score,
                "status": s.status,
                "recommended_platform": s.recommended_platform,
            }
            for s in stories
        ],
    }
