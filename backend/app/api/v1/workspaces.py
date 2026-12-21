from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.database.session import get_db
from app.models.activities import ActivityEvent
from app.models.analytics import AnalyticsRecord
from app.models.content import ContentDraft
from app.models.identity import User
from app.models.journal import JournalEntry
from app.models.projects import Project
from app.models.publishing import PublishedPost, ScheduledPost
from app.models.stories import Story
from app.models.teams import TeamNotification
from app.models.workspaces import AuditLog, Workspace, WorkspaceInvitation, WorkspaceMember, WorkspaceSetting
from app.services.demo_service import seed_demo_workspace
from app.services.workspace_service import ROLE_RANK, create_workspace, invite_member, record_audit_log

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


class CreateWorkspaceBody(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    description: str | None = None


class UpdateWorkspaceBody(BaseModel):
    name: str | None = None
    description: str | None = None
    default_timezone: str | None = None
    require_approval_before_publish: bool | None = None
    allow_ai_private_repo_context: bool | None = None


class InviteMemberBody(BaseModel):
    email: EmailStr
    role: str = "contributor"


class UpdateRoleBody(BaseModel):
    role: str


@router.get("")
def list_workspaces(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    memberships = db.scalars(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)).all()
    role_map = {m.workspace_id: m.role for m in memberships}
    ws_ids = list(role_map.keys())
    rows = (
        db.scalars(select(Workspace).where(Workspace.id.in_(ws_ids), Workspace.deleted_at.is_(None))).all()
        if ws_ids
        else []
    )
    return {
        "workspaces": [
            {
                "id": w.id,
                "name": w.name,
                "slug": w.slug,
                "description": w.description,
                "is_demo": w.is_demo,
                "role": role_map.get(w.id, "viewer"),
                "created_at": w.created_at.isoformat(),
            }
            for w in rows
        ]
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ws(
    body: CreateWorkspaceBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ws = create_workspace(db, owner=user, name=body.name, description=body.description)
    return {"workspace": {"id": ws.id, "name": ws.name, "slug": ws.slug, "description": ws.description, "role": "owner"}}


@router.post("/demo/seed")
def seed_demo(
    reset: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return seed_demo_workspace(db, user, reset=reset)


@router.get("/{workspace_id}")
def get_ws(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    mem = check_ws(db, workspace_id, user, min_role="viewer")
    ws = db.get(Workspace, workspace_id)
    if not ws or ws.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    settings = db.scalar(select(WorkspaceSetting).where(WorkspaceSetting.workspace_id == workspace_id))
    return {
        "workspace": {
            "id": ws.id,
            "name": ws.name,
            "slug": ws.slug,
            "description": ws.description,
            "is_demo": ws.is_demo,
            "role": mem.role,
            "settings": {
                "default_timezone": settings.default_timezone if settings else "UTC",
                "require_approval_before_publish": settings.require_approval_before_publish if settings else True,
                "allow_ai_private_repo_context": settings.allow_ai_private_repo_context if settings else False,
            },
        }
    }


@router.patch("/{workspace_id}")
def update_ws(
    workspace_id: str,
    body: UpdateWorkspaceBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="admin")
    ws = db.get(Workspace, workspace_id)
    if not ws or ws.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found")
    if body.name is not None:
        ws.name = body.name.strip() or ws.name
    if body.description is not None:
        ws.description = body.description
    settings = db.scalar(select(WorkspaceSetting).where(WorkspaceSetting.workspace_id == workspace_id))
    if not settings:
        settings = WorkspaceSetting(workspace_id=workspace_id)
        db.add(settings)
    if body.default_timezone is not None:
        settings.default_timezone = body.default_timezone
    if body.require_approval_before_publish is not None:
        settings.require_approval_before_publish = body.require_approval_before_publish
    if body.allow_ai_private_repo_context is not None:
        settings.allow_ai_private_repo_context = body.allow_ai_private_repo_context
    record_audit_log(db, workspace_id, user.id, "workspace.updated", "workspace", workspace_id)
    db.commit()
    return {"workspace": {"id": ws.id, "name": ws.name, "slug": ws.slug, "description": ws.description}}


@router.get("/{workspace_id}/overview")
def workspace_overview(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    ws = db.get(Workspace, workspace_id)
    projects = db.scalars(
        select(Project).where(Project.workspace_id == workspace_id, Project.deleted_at.is_(None)).limit(6)
    ).all()
    recent_activities = db.scalars(
        select(ActivityEvent)
        .where(ActivityEvent.workspace_id == workspace_id, ActivityEvent.deleted_at.is_(None))
        .order_by(ActivityEvent.event_timestamp.desc())
        .limit(8)
    ).all()
    stories = db.scalars(
        select(Story)
        .where(Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
        .order_by(Story.score.desc())
        .limit(4)
    ).all()
    drafts = db.scalars(
        select(ContentDraft)
        .where(ContentDraft.workspace_id == workspace_id, ContentDraft.deleted_at.is_(None))
        .order_by(ContentDraft.updated_at.desc())
        .limit(5)
    ).all()
    upcoming = db.scalars(
        select(ScheduledPost)
        .where(ScheduledPost.workspace_id == workspace_id, ScheduledPost.status == "scheduled")
        .order_by(ScheduledPost.scheduled_for.asc())
        .limit(5)
    ).all()
    total_impressions = (
        db.scalar(select(func.sum(AnalyticsRecord.impressions)).where(AnalyticsRecord.workspace_id == workspace_id))
        or 0
    )
    published_count = (
        db.scalar(select(func.count(PublishedPost.id)).where(PublishedPost.workspace_id == workspace_id)) or 0
    )
    return {
        "workspace": {"id": ws.id, "name": ws.name, "is_demo": ws.is_demo} if ws else None,
        "summary": {
            "projects_count": len(projects),
            "activities_count": len(recent_activities),
            "stories_count": len(stories),
            "drafts_count": len(drafts),
            "scheduled_count": len(upcoming),
            "published_count": published_count,
            "recorded_impressions": total_impressions,
        },
        "projects": [{"id": p.id, "name": p.name, "status": p.status, "technologies": p.technologies} for p in projects],
        "recent_activities": [
            {
                "id": a.id,
                "title": a.title,
                "event_type": a.event_type,
                "source_integration": a.source_integration,
                "event_timestamp": a.event_timestamp.isoformat(),
            }
            for a in recent_activities
        ],
        "recommended_stories": [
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
        "content_pipeline": [
            {"id": d.id, "title": d.title, "platform": d.platform, "status": d.status} for d in drafts
        ],
        "upcoming_publishing": [
            {
                "id": u.id,
                "draft_id": u.draft_id,
                "platform": u.platform,
                "scheduled_for": u.scheduled_for.isoformat(),
                "status": u.status,
            }
            for u in upcoming
        ],
    }


@router.get("/{workspace_id}/members")
def list_members(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    members = db.scalars(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)).all()
    users = {
        u.id: u
        for u in db.scalars(select(User).where(User.id.in_([m.user_id for m in members]))).all()
    }
    invites = db.scalars(
        select(WorkspaceInvitation).where(WorkspaceInvitation.workspace_id == workspace_id)
    ).all()
    return {
        "members": [
            {
                "id": m.id,
                "user_id": m.user_id,
                "email": users[m.user_id].email if m.user_id in users else "",
                "name": users[m.user_id].name if m.user_id in users else "",
                "role": m.role,
            }
            for m in members
        ],
        "invitations": [
            {"id": i.id, "email": i.email, "role": i.role, "status": i.status} for i in invites
        ],
    }


@router.post("/{workspace_id}/invitations", status_code=status.HTTP_201_CREATED)
def invite_ws_member(
    workspace_id: str,
    body: InviteMemberBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="admin")
    inv = invite_member(db, workspace_id, user.id, body.email, body.role)
    return {"invitation": {"id": inv.id, "email": inv.email, "role": inv.role, "status": inv.status}}


@router.patch("/{workspace_id}/members/{member_user_id}")
def change_member_role(
    workspace_id: str,
    member_user_id: str,
    body: UpdateRoleBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="admin")
    if body.role not in ROLE_RANK or body.role == "owner":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
    mem = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == member_user_id,
        )
    )
    if not mem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    if mem.role == "owner":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change owner role")
    mem.role = body.role
    record_audit_log(db, workspace_id, user.id, "workspace.role_updated", "workspace_member", mem.id, {"role": body.role})
    db.commit()
    return {"member": {"user_id": mem.user_id, "role": mem.role}}


@router.delete("/{workspace_id}/members/{member_user_id}")
def remove_member(
    workspace_id: str,
    member_user_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="admin")
    mem = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == member_user_id,
        )
    )
    if not mem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    if mem.role == "owner":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove workspace owner")
    db.delete(mem)
    record_audit_log(db, workspace_id, user.id, "workspace.member_removed", "workspace_member", member_user_id)
    db.commit()
    return {"status": "removed"}


@router.get("/{workspace_id}/audit-logs")
def get_audit_logs(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="admin")
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.workspace_id == workspace_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    ).all()
    return {
        "audit_logs": [
            {
                "id": r.id,
                "actor_id": r.actor_id,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "metadata": r.metadata_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/{workspace_id}/notifications")
def list_notifications(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(
        select(TeamNotification)
        .where(TeamNotification.workspace_id == workspace_id, TeamNotification.user_id == user.id)
        .order_by(TeamNotification.created_at.desc())
        .limit(50)
    ).all()
    return {
        "unread_count": sum(1 for r in rows if not r.is_read),
        "notifications": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "message": r.message,
                "link_url": r.link_url,
                "is_read": r.is_read,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/{workspace_id}/notifications/{notification_id}/read")
def mark_notification_read(
    workspace_id: str,
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="viewer")
    row = db.scalar(
        select(TeamNotification).where(
            TeamNotification.id == notification_id,
            TeamNotification.workspace_id == workspace_id,
            TeamNotification.user_id == user.id,
        )
    )
    if row:
        row.is_read = True
        db.commit()
    return {"status": "read"}


@router.get("/{workspace_id}/search")
def search_workspace(
    workspace_id: str,
    q: str = Query(min_length=1, max_length=120),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    like = f"%{q.strip()}%"
    projects = db.scalars(
        select(Project)
        .where(
            Project.workspace_id == workspace_id,
            Project.deleted_at.is_(None),
            or_(Project.name.ilike(like), Project.description.ilike(like)),
        )
        .limit(10)
    ).all()
    activities = db.scalars(
        select(ActivityEvent)
        .where(
            ActivityEvent.workspace_id == workspace_id,
            ActivityEvent.deleted_at.is_(None),
            or_(ActivityEvent.title.ilike(like), ActivityEvent.description.ilike(like)),
        )
        .limit(10)
    ).all()
    stories = db.scalars(
        select(Story)
        .where(
            Story.workspace_id == workspace_id,
            Story.deleted_at.is_(None),
            or_(Story.title.ilike(like), Story.summary.ilike(like)),
        )
        .limit(10)
    ).all()
    journal = db.scalars(
        select(JournalEntry)
        .where(
            JournalEntry.workspace_id == workspace_id,
            JournalEntry.deleted_at.is_(None),
            or_(JournalEntry.title.ilike(like), JournalEntry.body_markdown.ilike(like)),
        )
        .limit(10)
    ).all()
    drafts = db.scalars(
        select(ContentDraft)
        .where(
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.deleted_at.is_(None),
            or_(ContentDraft.title.ilike(like), ContentDraft.body.ilike(like)),
        )
        .limit(10)
    ).all()
    published = db.scalars(
        select(PublishedPost)
        .where(
            PublishedPost.workspace_id == workspace_id,
            or_(PublishedPost.title.ilike(like), PublishedPost.body.ilike(like)),
        )
        .limit(10)
    ).all()
    return {
        "query": q,
        "results": {
            "projects": [{"id": p.id, "title": p.name, "status": p.status} for p in projects],
            "activities": [{"id": a.id, "title": a.title, "event_type": a.event_type} for a in activities],
            "stories": [{"id": s.id, "title": s.title, "status": s.status} for s in stories],
            "journal": [{"id": j.id, "title": j.title, "entry_date": j.entry_date.isoformat()} for j in journal],
            "drafts": [{"id": d.id, "title": d.title, "platform": d.platform} for d in drafts],
            "published": [{"id": p.id, "title": p.title, "platform": p.platform} for p in published],
        },
    }
