from __future__ import annotations

from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_signed_state,
    encrypt_secret,
    generate_secure_token,
    hash_password,
    hash_token,
    rate_limiter,
    verify_password,
    verify_signed_state,
)
from app.database.base import utcnow
from app.models.billing import Subscription, SubscriptionPlan
from app.models.identity import (
    Account,
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserPreference,
    UserProfile,
    UserSession,
)
from app.models.workspaces import Workspace, WorkspaceMember, WorkspaceSetting


DEFAULT_PLANS = [
    {
        "code": "free",
        "name": "Free",
        "description": "Personal workspace for builders getting started with build-in-public.",
        "monthly_price_cents": 0,
        "max_projects": 3,
        "max_members": 1,
        "monthly_ai_generations": 40,
        "features": {
            "voice_profiles": False,
            "public_pages": True,
            "advanced_analytics": False,
            "team_approvals": False,
        },
    },
    {
        "code": "pro",
        "name": "Pro",
        "description": "For active developers and indie hackers shipping weekly.",
        "monthly_price_cents": 1900,
        "max_projects": 10,
        "max_members": 2,
        "monthly_ai_generations": 300,
        "features": {
            "voice_profiles": True,
            "public_pages": True,
            "advanced_analytics": True,
            "team_approvals": False,
        },
    },
    {
        "code": "creator",
        "name": "Creator",
        "description": "Multi-platform storytelling, voice profiles, and public journey pages.",
        "monthly_price_cents": 3900,
        "max_projects": 25,
        "max_members": 5,
        "monthly_ai_generations": 1000,
        "features": {
            "voice_profiles": True,
            "public_pages": True,
            "advanced_analytics": True,
            "team_approvals": True,
        },
    },
    {
        "code": "team",
        "name": "Team",
        "description": "Collaborative workspaces, RBAC, approval queues, and shared analytics.",
        "monthly_price_cents": 7900,
        "max_projects": 100,
        "max_members": 25,
        "monthly_ai_generations": 5000,
        "features": {
            "voice_profiles": True,
            "public_pages": True,
            "advanced_analytics": True,
            "team_approvals": True,
        },
    },
]


def ensure_default_plans(db: Session) -> dict[str, SubscriptionPlan]:
    existing = {p.code: p for p in db.scalars(select(SubscriptionPlan)).all()}
    for plan_def in DEFAULT_PLANS:
        if plan_def["code"] not in existing:
            plan = SubscriptionPlan(**plan_def)
            db.add(plan)
            db.flush()
            existing[plan.code] = plan
    return existing


def _slugify(value: str) -> str:
    clean = "".join(ch.lower() if ch.isalnum() else "-" for ch in value).strip("-")
    while "--" in clean:
        clean = clean.replace("--", "-")
    return clean[:80] or "workspace"


def create_default_workspace_for_user(db: Session, user: User) -> Workspace:
    plans = ensure_default_plans(db)
    base_slug = _slugify(f"{user.name}-workspace")
    slug = base_slug
    suffix = 1
    while db.scalar(select(Workspace).where(Workspace.slug == slug)):
        slug = f"{base_slug}-{suffix}"
        suffix += 1

    ws = Workspace(
        name=f"{user.name.split()[0]}'s Workspace",
        slug=slug,
        description="Personal BuildWitness workspace",
        owner_id=user.id,
        is_demo=False,
    )
    db.add(ws)
    db.flush()

    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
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
    return ws


def _ensure_user_records(db: Session, user: User) -> None:
    if not db.scalar(select(UserProfile).where(UserProfile.user_id == user.id)):
        db.add(UserProfile(user_id=user.id))
    if not db.scalar(select(UserPreference).where(UserPreference.user_id == user.id)):
        db.add(UserPreference(user_id=user.id))
    has_ws = db.scalar(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id))
    if not has_ws:
        create_default_workspace_for_user(db, user)


def issue_session(
    db: Session, user: User, ip_address: str | None = None, user_agent: str | None = None
) -> tuple[str, UserSession]:
    settings = get_settings()
    raw_token = generate_secure_token(32)
    sess = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=utcnow() + timedelta(hours=settings.session_ttl_hours),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:500] or None,
    )
    db.add(sess)
    db.flush()
    return raw_token, sess


def register_with_email(
    db: Session,
    email: str,
    password: str,
    name: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = email.strip().lower()
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 8 characters long",
        )
    existing = db.scalar(select(User).where(User.email == normalized_email, User.deleted_at.is_(None)))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=normalized_email,
        name=name.strip() or normalized_email.split("@")[0],
        password_hash=hash_password(password),
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    db.flush()
    _ensure_user_records(db, user)

    verify_raw = generate_secure_token(24)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(verify_raw),
            expires_at=utcnow() + timedelta(hours=24),
        )
    )
    session_token, _ = issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    db.refresh(user)
    return user, session_token, verify_raw


def login_with_email(
    db: Session,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str]:
    normalized_email = email.strip().lower()
    rate_key = f"login:{ip_address or 'unknown'}:{normalized_email}"
    if not rate_limiter.allow(rate_key, max_requests=10, window_seconds=300):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
        )

    user = db.scalar(select(User).where(User.email == normalized_email, User.deleted_at.is_(None)))
    if not user or not user.password_hash or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    session_token, _ = issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    db.refresh(user)
    return user, session_token


def verify_email_token(db: Session, raw_token: str) -> User:
    rec = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_token(raw_token),
            EmailVerificationToken.used_at.is_(None),
        )
    )
    if not rec or rec.expires_at.replace(tzinfo=utcnow().tzinfo) < utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token")
    user = db.get(User, rec.user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    rec.used_at = utcnow()
    user.email_verified = True
    db.commit()
    return user


def request_password_reset(db: Session, email: str) -> str | None:
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email, User.deleted_at.is_(None)))
    if not user:
        return None  # prevent account enumeration
    raw = generate_secure_token(24)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(hours=2),
        )
    )
    db.commit()
    return raw


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    if len(new_password) < 8:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 8 characters")
    rec = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_token(raw_token),
            PasswordResetToken.used_at.is_(None),
        )
    )
    if not rec or rec.expires_at.replace(tzinfo=utcnow().tzinfo) < utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    user = db.get(User, rec.user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.password_hash = hash_password(new_password)
    rec.used_at = utcnow()
    # Revoke active sessions on password reset
    for sess in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))):
        sess.revoked_at = utcnow()
    db.commit()


def build_google_authorize_url(redirect_uri: str | None = None) -> tuple[str, str]:
    settings = get_settings()
    if not settings.google_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.",
        )
    callback_uri = redirect_uri or f"{settings.auth_url.rstrip('/')}/auth/callback"
    state = create_signed_state({"provider": "google", "redirect_uri": callback_uri})
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": callback_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
        "state": state,
    }
    return f"{settings.google_oauth_authorize_url}?{urlencode(params)}", state


def complete_google_oauth(
    db: Session,
    code: str,
    state: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
    http_client: httpx.Client | None = None,
) -> tuple[User, str, bool]:
    settings = get_settings()
    if not settings.google_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server.",
        )
    state_data = verify_signed_state(state)
    if not state_data or state_data.get("provider") != "google":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OAuth state")

    redirect_uri = str(state_data.get("redirect_uri") or f"{settings.auth_url.rstrip('/')}/auth/callback")
    client = http_client or httpx.Client(timeout=10.0)
    should_close = http_client is None
    try:
        token_resp = client.post(
            settings.google_oauth_token_url,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Failed to exchange Google OAuth authorization code",
            )
        token_payload: dict[str, Any] = token_resp.json()
        access_token = token_payload.get("access_token")
        if not access_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing access token from Google")

        userinfo_resp = client.get(
            settings.google_oauth_userinfo_url,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Failed to fetch Google user profile")
        profile: dict[str, Any] = userinfo_resp.json()
    finally:
        if should_close:
            client.close()

    sub = str(profile.get("sub") or "")
    email = str(profile.get("email") or "").strip().lower()
    if not sub or not email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incomplete Google profile response")

    account = db.scalar(
        select(Account).where(Account.provider == "google", Account.provider_account_id == sub)
    )
    is_new_user = False
    if account:
        user = db.get(User, account.user_id)
        if not user or user.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is no longer active")
        account.access_token_encrypted = encrypt_secret(access_token)
        if token_payload.get("refresh_token"):
            account.refresh_token_encrypted = encrypt_secret(token_payload["refresh_token"])
    else:
        user = db.scalar(select(User).where(User.email == email, User.deleted_at.is_(None)))
        if not user:
            is_new_user = True
            user = User(
                email=email,
                name=str(profile.get("name") or email.split("@")[0]),
                avatar_url=profile.get("picture"),
                email_verified=bool(profile.get("email_verified", True)),
                is_active=True,
            )
            db.add(user)
            db.flush()
            _ensure_user_records(db, user)
        else:
            if not user.avatar_url and profile.get("picture"):
                user.avatar_url = profile.get("picture")
            user.email_verified = True

        db.add(
            Account(
                user_id=user.id,
                provider="google",
                provider_account_id=sub,
                access_token_encrypted=encrypt_secret(access_token),
                refresh_token_encrypted=encrypt_secret(token_payload.get("refresh_token", "")) or None,
                scope=token_payload.get("scope"),
            )
        )

    session_token, _ = issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    db.refresh(user)
    return user, session_token, is_new_user


def get_user_by_session_token(db: Session, raw_token: str) -> tuple[User, UserSession] | None:
    if not raw_token:
        return None
    sess = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(raw_token),
            UserSession.revoked_at.is_(None),
        )
    )
    if not sess or sess.expires_at.replace(tzinfo=utcnow().tzinfo) < utcnow():
        return None
    user = db.get(User, sess.user_id)
    if not user or user.deleted_at is not None or not user.is_active:
        return None
    return user, sess


def revoke_session(db: Session, session_id: str, user_id: str) -> None:
    sess = db.scalar(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id))
    if sess and sess.revoked_at is None:
        sess.revoked_at = utcnow()
        db.commit()


def delete_user_account(db: Session, user: User) -> None:
    now = utcnow()
    user.deleted_at = now
    user.is_active = False
    user.email = f"deleted-{user.id}@deleted.buildwitness.local"
    user.password_hash = None
    for sess in db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))):
        sess.revoked_at = now
    for acct in db.scalars(select(Account).where(Account.user_id == user.id)):
        db.delete(acct)
    db.commit()
