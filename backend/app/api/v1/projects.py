from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.core.storage import StorageService
from app.database.base import utcnow
from app.database.session import get_db
from app.models.identity import User
from app.models.projects import Project, ProjectMilestone, ProjectTag
from app.services.project_service import create_project, get_project_dashboard
from app.services.workspace_service import record_audit_log

router = APIRouter(prefix="/workspaces/{workspace_id}/projects", tags=["projects"])


class ProjectCreateBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    logo_url: str | None = None
    website_url: str | None = None
    repository_url: str | None = None
    category: str = "saas"
    technologies: list[str] = Field(default_factory=list)
    status: str = "in_development"
    visibility: str = "private"
    start_date: date | None = None
    target_launch_date: date | None = None
    goals: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class ProjectUpdateBody(BaseModel):
    name: str | None = None
    description: str | None = None
    logo_url: str | None = None
    website_url: str | None = None
    repository_url: str | None = None
    category: str | None = None
    technologies: list[str] | None = None
    status: str | None = None
    visibility: str | None = None
    start_date: date | None = None
    target_launch_date: date | None = None
    goals: list[str] | None = None


class MilestoneCreateBody(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str | None = None
    status: str = "planned"
    due_date: date | None = None


def _serialize_project(db: Session, p: Project) -> dict[str, Any]:
    tags = [t.name for t in db.scalars(select(ProjectTag).where(ProjectTag.project_id == p.id)).all()]
    return {
        "id": p.id,
        "workspace_id": p.workspace_id,
        "name": p.name,
        "slug": p.slug,
        "description": p.description,
        "logo_url": p.logo_url,
        "website_url": p.website_url,
        "repository_url": p.repository_url,
        "category": p.category,
        "technologies": p.technologies,
        "status": p.status,
        "visibility": p.visibility,
        "start_date": p.start_date.isoformat() if p.start_date else None,
        "target_launch_date": p.target_launch_date.isoformat() if p.target_launch_date else None,
        "goals": p.goals,
        "tags": tags,
        "created_at": p.created_at.isoformat(),
    }


@router.get("")
def list_projects(
    workspace_id: str,
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    q = select(Project).where(Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    if status_filter:
        q = q.where(Project.status == status_filter)
    rows = db.scalars(q.order_by(Project.created_at.desc())).all()
    return {"projects": [_serialize_project(db, p) for p in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ws_project(
    workspace_id: str,
    body: ProjectCreateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    project = create_project(db, workspace_id, user.id, body.model_dump())
    return {"project": _serialize_project(db, project)}


@router.get("/{project_id}/dashboard")
def project_dashboard(
    workspace_id: str,
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    return get_project_dashboard(db, workspace_id, project_id)


@router.patch("/{project_id}")
def update_project(
    workspace_id: str,
    project_id: str,
    body: ProjectUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    for field, val in body.model_dump(exclude_unset=True).items():
        setattr(project, field, val)
    record_audit_log(db, workspace_id, user.id, "project.updated", "project", project.id)
    db.commit()
    db.refresh(project)
    return {"project": _serialize_project(db, project)}


@router.post("/{project_id}/archive")
def archive_project(
    workspace_id: str,
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    project.status = "archived"
    record_audit_log(db, workspace_id, user.id, "project.archived", "project", project.id)
    db.commit()
    return {"project": _serialize_project(db, project)}


@router.delete("/{project_id}")
def delete_project(
    workspace_id: str,
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="admin")
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    project.deleted_at = utcnow()
    record_audit_log(db, workspace_id, user.id, "project.deleted", "project", project.id)
    db.commit()
    return {"status": "deleted"}


@router.post("/{project_id}/milestones", status_code=status.HTTP_201_CREATED)
def add_milestone(
    workspace_id: str,
    project_id: str,
    body: MilestoneCreateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    m = ProjectMilestone(
        project_id=project.id,
        title=body.title,
        description=body.description,
        status=body.status,
        due_date=body.due_date,
        completed_at=utcnow() if body.status == "completed" else None,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {
        "milestone": {
            "id": m.id,
            "title": m.title,
            "description": m.description,
            "status": m.status,
            "due_date": m.due_date.isoformat() if m.due_date else None,
        }
    }


@router.post("/uploads")
async def upload_media(
    workspace_id: str,
    category: str = Query(default="screenshots"),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    data = await file.read()
    stored = StorageService().save(
        workspace_id=workspace_id,
        category=category,
        filename=file.filename or "",
        content_type=file.content_type or "",
        data=data,
    )
    return {
        "file": {
            "storage_key": stored.storage_key,
            "filename": stored.filename,
            "mime_type": stored.mime_type,
            "size_bytes": stored.size_bytes,
        }
    }
