from __future__ import annotations

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.identity import User, UserSession
from app.services.auth_service import get_user_by_session_token
from app.services.workspace_service import require_workspace_role


def extract_session_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    settings = get_settings()
    cookie_token = request.cookies.get(settings.session_cookie_name)
    if cookie_token:
        return cookie_token
    return None


def get_current_user_and_session(
    request: Request,
    db: Session = Depends(get_db),
) -> tuple[User, UserSession]:
    token = extract_session_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    result = get_user_by_session_token(db, token)
    if not result:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    return result


def get_current_user(
    pair: tuple[User, UserSession] = Depends(get_current_user_and_session),
) -> User:
    return pair[0]


def set_session_cookie(response: Response, session_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_token,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(key=settings.session_cookie_name, path="/")


def check_ws(db: Session, workspace_id: str, user: User, min_role: str = "viewer"):
    return require_workspace_role(db, workspace_id, user.id, min_role=min_role)
