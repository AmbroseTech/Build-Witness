from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import (
    clear_session_cookie,
    get_current_user,
    get_current_user_and_session,
    set_session_cookie,
)
from app.core.config import get_settings
from app.database.session import get_db
from app.models.activities import ActivityEvent
from app.models.content import ContentDraft
from app.models.identity import User, UserPreference, UserProfile, UserSession
from app.models.journal import JournalEntry
from app.models.projects import Project
from app.models.stories import Story
from app.models.workspaces import Workspace, WorkspaceMember
from app.services.auth_service import (
    build_google_authorize_url,
    complete_google_oauth,
    delete_user_account,
    login_with_email,
    register_with_email,
    request_password_reset,
    reset_password,
    revoke_session,
    verify_email_token,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleCallbackRequest(BaseModel):
    code: str
    state: str


class PasswordResetRequestBody(BaseModel):
    email: EmailStr


class PasswordResetConfirmBody(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateBody(BaseModel):
    name: str | None = None
    avatar_url: str | None = None
    creator_type: str | None = None
    headline: str | None = None
    bio: str | None = None
    website_url: str | None = None
    github_handle: str | None = None
    x_handle: str | None = None
    linkedin_url: str | None = None
    goals: list[str] | None = None
    preferred_platforms: list[str] | None = None


class PreferencesUpdateBody(BaseModel):
    timezone: str | None = None
    language: str | None = None
    theme: str | None = None
    notification_preferences: dict[str, Any] | None = None


class OnboardingUpdateBody(BaseModel):
    step: int = Field(ge=1, le=7)
    completed: bool = False
    creator_type: str | None = None
    goals: list[str] | None = None
    preferred_platforms: list[str] | None = None
    writing_preferences: dict[str, Any] | None = None


def _serialize_user(db: Session, user: User) -> dict[str, Any]:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    memberships = db.scalars(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)).all()
    ws_ids = [m.workspace_id for m in memberships]
    workspaces = (
        db.scalars(select(Workspace).where(Workspace.id.in_(ws_ids), Workspace.deleted_at.is_(None))).all()
        if ws_ids
        else []
    )
    role_map = {m.workspace_id: m.role for m in memberships}
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "avatar_url": user.avatar_url,
        "email_verified": user.email_verified,
        "profile": {
            "creator_type": profile.creator_type if profile else "developer",
            "headline": profile.headline if profile else None,
            "bio": profile.bio if profile else None,
            "website_url": profile.website_url if profile else None,
            "github_handle": profile.github_handle if profile else None,
            "x_handle": profile.x_handle if profile else None,
            "linkedin_url": profile.linkedin_url if profile else None,
            "goals": profile.goals if profile else [],
            "preferred_platforms": profile.preferred_platforms if profile else [],
            "onboarding_completed": profile.onboarding_completed if profile else False,
            "onboarding_step": profile.onboarding_step if profile else 1,
            "onboarding_data": profile.onboarding_data if profile else {},
        },
        "preferences": {
            "timezone": prefs.timezone if prefs else "UTC",
            "language": prefs.language if prefs else "en",
            "theme": prefs.theme if prefs else "dark",
            "notification_preferences": prefs.notification_preferences if prefs else {},
        },
        "workspaces": [
            {
                "id": w.id,
                "name": w.name,
                "slug": w.slug,
                "is_demo": w.is_demo,
                "role": role_map.get(w.id, "viewer"),
            }
            for w in workspaces
        ],
    }


@router.get("/providers")
def auth_providers() -> dict[str, Any]:
    settings = get_settings()
    return {
        "google": {
            "enabled": settings.google_oauth_configured,
            "setup_message": (
                "Google OAuth 2.0 is ready."
                if settings.google_oauth_configured
                else "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in your environment to enable Google Sign-In."
            ),
        },
        "email_password": {"enabled": True},
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    user, session_token, verify_token = register_with_email(
        db, email=body.email, password=body.password, name=body.name, ip_address=ip, user_agent=ua
    )
    set_session_cookie(response, session_token)
    out = {"user": _serialize_user(db, user), "session_token": session_token}
    if not get_settings().is_production:
        out["verification_token_dev"] = verify_token
    return out


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    user, session_token = login_with_email(
        db, email=body.email, password=body.password, ip_address=ip, user_agent=ua
    )
    set_session_cookie(response, session_token)
    return {"user": _serialize_user(db, user), "session_token": session_token}


@router.post("/logout")
def logout(
    response: Response,
    pair: tuple[User, UserSession] = Depends(get_current_user_and_session),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user, sess = pair
    revoke_session(db, sess.id, user.id)
    clear_session_cookie(response)
    return {"status": "signed_out"}


@router.post("/verify-email")
def verify_email(token: str = Query(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    user = verify_email_token(db, token)
    return {"status": "verified", "email": user.email}


@router.post("/password-reset/request")
def password_reset_request(body: PasswordResetRequestBody, db: Session = Depends(get_db)) -> dict[str, Any]:
    raw = request_password_reset(db, body.email)
    out: dict[str, Any] = {"status": "If an account exists for that email, a reset link has been generated."}
    if raw and not get_settings().is_production:
        out["reset_token_dev"] = raw
    return out


@router.post("/password-reset/confirm")
def password_reset_confirm(body: PasswordResetConfirmBody, db: Session = Depends(get_db)) -> dict[str, str]:
    reset_password(db, body.token, body.new_password)
    return {"status": "password_updated"}


@router.get("/google/authorize")
def google_authorize(redirect_uri: str | None = Query(default=None)) -> dict[str, str]:
    url, state = build_google_authorize_url(redirect_uri=redirect_uri)
    return {"authorize_url": url, "state": state}


@router.post("/google/callback")
def google_callback(
    body: GoogleCallbackRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    user, session_token, is_new = complete_google_oauth(
        db, code=body.code, state=body.state, ip_address=ip, user_agent=ua
    )
    set_session_cookie(response, session_token)
    return {"user": _serialize_user(db, user), "session_token": session_token, "is_new_user": is_new}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"user": _serialize_user(db, user)}


@router.patch("/profile")
def update_profile(
    body: ProfileUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if body.name is not None:
        user.name = body.name.strip() or user.name
    if body.avatar_url is not None:
        user.avatar_url = body.avatar_url
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    for field in (
        "creator_type",
        "headline",
        "bio",
        "website_url",
        "github_handle",
        "x_handle",
        "linkedin_url",
        "goals",
        "preferred_platforms",
    ):
        val = getattr(body, field)
        if val is not None:
            setattr(profile, field, val)
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(db, user)}


@router.patch("/preferences")
def update_preferences(
    body: PreferencesUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    if not prefs:
        prefs = UserPreference(user_id=user.id)
        db.add(prefs)
    if body.timezone is not None:
        prefs.timezone = body.timezone
    if body.language is not None:
        prefs.language = body.language
    if body.theme is not None:
        prefs.theme = body.theme
    if body.notification_preferences is not None:
        prefs.notification_preferences = {**(prefs.notification_preferences or {}), **body.notification_preferences}
    db.commit()
    return {"user": _serialize_user(db, user)}


@router.post("/onboarding")
def save_onboarding(
    body: OnboardingUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if not profile:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    profile.onboarding_step = body.step
    profile.onboarding_completed = body.completed or profile.onboarding_completed
    if body.creator_type is not None:
        profile.creator_type = body.creator_type
    if body.goals is not None:
        profile.goals = body.goals
    if body.preferred_platforms is not None:
        profile.preferred_platforms = body.preferred_platforms
    if body.writing_preferences is not None:
        profile.onboarding_data = {**(profile.onboarding_data or {}), "writing_preferences": body.writing_preferences}
    db.commit()
    return {"user": _serialize_user(db, user)}


@router.get("/sessions")
def list_sessions(
    pair: tuple[User, UserSession] = Depends(get_current_user_and_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user, current = pair
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.created_at.desc())
    ).all()
    return {
        "sessions": [
            {
                "id": s.id,
                "ip_address": s.ip_address,
                "user_agent": s.user_agent,
                "created_at": s.created_at.isoformat(),
                "expires_at": s.expires_at.isoformat(),
                "is_current": s.id == current.id,
            }
            for s in rows
        ]
    }


@router.delete("/sessions/{session_id}")
def revoke_user_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    revoke_session(db, session_id, user.id)
    return {"status": "revoked"}


@router.get("/export")
def export_user_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    memberships = db.scalars(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)).all()
    ws_ids = [m.workspace_id for m in memberships]
    projects = db.scalars(select(Project).where(Project.workspace_id.in_(ws_ids))).all() if ws_ids else []
    activities = db.scalars(select(ActivityEvent).where(ActivityEvent.workspace_id.in_(ws_ids))).all() if ws_ids else []
    stories = db.scalars(select(Story).where(Story.workspace_id.in_(ws_ids))).all() if ws_ids else []
    journal = db.scalars(select(JournalEntry).where(JournalEntry.workspace_id.in_(ws_ids))).all() if ws_ids else []
    drafts = db.scalars(select(ContentDraft).where(ContentDraft.workspace_id.in_(ws_ids))).all() if ws_ids else []
    return {
        "user": _serialize_user(db, user),
        "projects": [{"id": p.id, "name": p.name, "status": p.status} for p in projects],
        "activities_count": len(activities),
        "stories": [{"id": s.id, "title": s.title, "status": s.status} for s in stories],
        "journal_entries": [{"id": j.id, "title": j.title, "entry_date": j.entry_date.isoformat()} for j in journal],
        "drafts": [{"id": d.id, "title": d.title, "platform": d.platform, "status": d.status} for d in drafts],
    }


@router.delete("/account")
def delete_account(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    delete_user_account(db, user)
    clear_session_cookie(response)
    return {"status": "account_deleted"}
