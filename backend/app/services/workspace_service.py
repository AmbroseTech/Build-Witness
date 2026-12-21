from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import generate_secure_token, hash_token
from app.database.base import utcnow
from app.models.billing import Subscription
from app.models.identity import User
from app.models.workspaces import AuditLog, Workspace, WorkspaceInvitation, WorkspaceMember, WorkspaceSetting
from app.services.auth_service import _slugify, ensure_default_plans

ROLE_RANK: dict[str, int] = {
    "viewer": 1,
    "contributor": 2,
    "editor": 3,
    "admin": 4,
    "owner": 5,
}


def record_audit_log(
    db: Session,
    workspace_id: str,
    actor_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        workspace_id=workspace_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry


def require_workspace_role(db: Session, workspace_id: str, user_id: str, min_role: str = "viewer") -> WorkspaceMember:
    membership = db.scalar(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Workspace access denied")
    if ROLE_RANK.get(membership.role, 0) < ROLE_RANK.get(min_role, 1):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Requires '{min_role}' role or higher (current role: '{membership.role}')",
        )
    return membership


def create_workspace(db: Session, owner: User, name: str, description: str | None = None) -> Workspace:
    plans = ensure_default_plans(db)
    base_slug = _slugify(name)
    slug = base_slug
    idx = 1
    while db.scalar(select(Workspace).where(Workspace.slug == slug)):
        slug = f"{base_slug}-{idx}"
        idx += 1

    ws = Workspace(name=name.strip(), slug=slug, description=description, owner_id=owner.id, is_demo=False)
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=owner.id, role="owner"))
    db.add(WorkspaceSetting(workspace_id=ws.id))
    db.add(
        Subscription(
            workspace_id=ws.id,
            plan_id=plans["free"].id,
            provider="none",
            status="active",
            is_paid_verified=False,
        )
    )
    record_audit_log(db, ws.id, owner.id, "workspace.created", "workspace", ws.id, {"name": ws.name})
    db.commit()
    db.refresh(ws)
    return ws


def invite_member(
    db: Session, workspace_id: str, actor_id: str, email: str, role: str
) -> WorkspaceInvitation:
    if role not in ROLE_RANK or role == "owner":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role for invitation")

    normalized_email = email.strip().lower()
    raw_token = generate_secure_token(24)
    invite = WorkspaceInvitation(
        workspace_id=workspace_id,
        email=normalized_email,
        role=role,
        invited_by=actor_id,
        token_hash=hash_token(raw_token),
        status="pending",
        expires_at=utcnow() + timedelta(days=7),
    )
    db.add(invite)

    # If the user already exists, attach them directly as a member as well so collaboration works immediately
    existing_user = db.scalar(select(User).where(User.email == normalized_email, User.deleted_at.is_(None)))
    if existing_user:
        existing_mem = db.scalar(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == existing_user.id,
            )
        )
        if not existing_mem:
            db.add(WorkspaceMember(workspace_id=workspace_id, user_id=existing_user.id, role=role))
            invite.status = "accepted"

    record_audit_log(
        db,
        workspace_id,
        actor_id,
        "workspace.member_invited",
        "workspace_invitation",
        invite.id,
        {"email": normalized_email, "role": role},
    )
    db.commit()
    db.refresh(invite)
    return invite
