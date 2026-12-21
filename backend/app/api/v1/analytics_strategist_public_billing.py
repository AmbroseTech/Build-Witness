from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.database.base import utcnow
from app.database.session import get_db
from app.models.analytics import AnalyticsImport
from app.models.billing import Invoice, Subscription, SubscriptionPlan, UsageRecord
from app.models.content import AIUsageRecord, ContentDraft, ContentVersion
from app.models.identity import User
from app.models.journal import JournalEntry
from app.models.projects import Project, ProjectMilestone
from app.models.public_pages import PublicMilestone, PublicProjectPage, PublicStory
from app.models.stories import Story
from app.models.strategist import AssistantConversation, AssistantMessage, AssistantSource
from app.services.ai_service import check_ai_provider_health, check_content_authenticity
from app.services.analytics_service import (
    build_analytics_dashboard,
    confirm_csv_import,
    parse_csv_preview,
    undo_analytics_import,
)
from app.services.auth_service import ensure_default_plans
from app.services.strategist_service import send_strategist_message

router = APIRouter(tags=["analytics-strategist-public-billing"])


class CsvPreviewBody(BaseModel):
    csv_text: str
    mapping: dict[str, str] = Field(default_factory=dict)


class CsvConfirmBody(BaseModel):
    filename: str = "analytics.csv"
    csv_text: str
    mapping: dict[str, str] = Field(default_factory=dict)
    project_id: str | None = None


class CreateConversationBody(BaseModel):
    title: str = "Strategy Session"
    project_id: str | None = None


class StrategistMessageBody(BaseModel):
    content: str = Field(min_length=1)


class PublicPageBody(BaseModel):
    project_id: str
    slug: str = Field(min_length=2, max_length=140)
    headline: str = Field(min_length=2, max_length=240)
    description: str | None = None
    is_published: bool = False
    show_repository_link: bool = False
    show_tech_stack: bool = True
    show_milestones: bool = True
    seo_title: str | None = None
    seo_description: str | None = None
    public_story_ids: list[str] = Field(default_factory=list)


# ---- ANALYTICS ----

@router.get("/workspaces/{workspace_id}/analytics/dashboard")
def analytics_dashboard(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    data = build_analytics_dashboard(db, workspace_id)
    imports = db.scalars(
        select(AnalyticsImport)
        .where(AnalyticsImport.workspace_id == workspace_id)
        .order_by(AnalyticsImport.created_at.desc())
        .limit(10)
    ).all()
    data["imports"] = [
        {
            "id": i.id,
            "filename": i.filename,
            "rows_imported": i.rows_imported,
            "rows_skipped_duplicate": i.rows_skipped_duplicate,
            "status": i.status,
            "created_at": i.created_at.isoformat(),
        }
        for i in imports
    ]
    return data


@router.post("/workspaces/{workspace_id}/analytics/import/preview")
def analytics_import_preview(
    workspace_id: str,
    body: CsvPreviewBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    return parse_csv_preview(body.csv_text, mapping=body.mapping)


@router.post("/workspaces/{workspace_id}/analytics/import/confirm", status_code=status.HTTP_201_CREATED)
def analytics_import_confirm(
    workspace_id: str,
    body: CsvConfirmBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    imp = confirm_csv_import(
        db,
        workspace_id=workspace_id,
        user_id=user.id,
        filename=body.filename,
        csv_text=body.csv_text,
        mapping=body.mapping,
        project_id=body.project_id,
    )
    return {
        "import": {
            "id": imp.id,
            "filename": imp.filename,
            "rows_imported": imp.rows_imported,
            "rows_skipped_duplicate": imp.rows_skipped_duplicate,
            "status": imp.status,
        }
    }


@router.post("/workspaces/{workspace_id}/analytics/imports/{import_id}/undo")
def analytics_import_undo(
    workspace_id: str,
    import_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    imp = undo_analytics_import(db, workspace_id, import_id)
    return {"import": {"id": imp.id, "status": imp.status}}


# ---- AI STRATEGIST ----

@router.get("/workspaces/{workspace_id}/strategist/conversations")
def list_conversations(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(
        select(AssistantConversation)
        .where(AssistantConversation.workspace_id == workspace_id, AssistantConversation.user_id == user.id)
        .order_by(AssistantConversation.updated_at.desc())
    ).all()
    return {
        "conversations": [
            {"id": c.id, "title": c.title, "project_id": c.project_id, "created_at": c.created_at.isoformat()}
            for c in rows
        ]
    }


@router.post("/workspaces/{workspace_id}/strategist/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    workspace_id: str,
    body: CreateConversationBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    conv = AssistantConversation(
        workspace_id=workspace_id, user_id=user.id, project_id=body.project_id, title=body.title
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {"conversation": {"id": conv.id, "title": conv.title, "project_id": conv.project_id}}


@router.get("/workspaces/{workspace_id}/strategist/conversations/{conversation_id}")
def get_conversation_history(
    workspace_id: str,
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    conv = db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.workspace_id == workspace_id,
            AssistantConversation.user_id == user.id,
        )
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    msgs = db.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.conversation_id == conv.id)
        .order_by(AssistantMessage.created_at.asc())
    ).all()
    out = []
    for m in msgs:
        srcs = db.scalars(select(AssistantSource).where(AssistantSource.message_id == m.id)).all()
        out.append(
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "provider": m.provider,
                "created_at": m.created_at.isoformat(),
                "sources": [{"type": s.source_type, "id": s.source_id, "label": s.label} for s in srcs],
            }
        )
    return {"conversation": {"id": conv.id, "title": conv.title}, "messages": out}


@router.post("/workspaces/{workspace_id}/strategist/conversations/{conversation_id}/messages")
def post_strategist_message(
    workspace_id: str,
    conversation_id: str,
    body: StrategistMessageBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    conv = db.scalar(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.workspace_id == workspace_id,
            AssistantConversation.user_id == user.id,
        )
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    msg, srcs = send_strategist_message(db, workspace_id, conv, body.content)
    return {
        "message": {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "provider": msg.provider,
            "sources": [{"type": s.source_type, "id": s.source_id, "label": s.label} for s in srcs],
        }
    }


@router.post("/workspaces/{workspace_id}/strategist/messages/{message_id}/to-draft", status_code=status.HTTP_201_CREATED)
def strategist_message_to_draft(
    workspace_id: str,
    message_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    msg = db.get(AssistantMessage, message_id)
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    draft = ContentDraft(
        workspace_id=workspace_id,
        author_id=user.id,
        title="Draft from AI Strategist",
        body=msg.content,
        platform="linkedin_post",
        mode="build_in_public",
        status="draft",
        quality_report=check_content_authenticity(msg.content, []),
    )
    db.add(draft)
    db.flush()
    db.add(ContentVersion(draft_id=draft.id, version_number=1, title=draft.title, body=draft.body, created_by=user.id))
    db.commit()
    return {"draft": {"id": draft.id, "title": draft.title}}


@router.post("/workspaces/{workspace_id}/strategist/messages/{message_id}/to-journal", status_code=status.HTTP_201_CREATED)
def strategist_message_to_journal(
    workspace_id: str,
    message_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    msg = db.get(AssistantMessage, message_id)
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    entry = JournalEntry(
        workspace_id=workspace_id,
        author_id=user.id,
        title=f"Strategy Reflection — {date.today().isoformat()}",
        body_markdown=msg.content,
        entry_type="reflection",
        entry_date=date.today(),
        visibility="private",
    )
    db.add(entry)
    db.commit()
    return {"entry": {"id": entry.id, "title": entry.title}}


# ---- PUBLIC PROJECT JOURNEY PAGES ----

@router.get("/workspaces/{workspace_id}/public-pages")
def list_public_pages(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(select(PublicProjectPage).where(PublicProjectPage.workspace_id == workspace_id)).all()
    return {
        "pages": [
            {
                "id": p.id,
                "project_id": p.project_id,
                "slug": p.slug,
                "headline": p.headline,
                "description": p.description,
                "is_published": p.is_published,
                "show_repository_link": p.show_repository_link,
                "show_tech_stack": p.show_tech_stack,
                "show_milestones": p.show_milestones,
            }
            for p in rows
        ]
    }


@router.post("/workspaces/{workspace_id}/public-pages", status_code=status.HTTP_201_CREATED)
def upsert_public_page(
    workspace_id: str,
    body: PublicPageBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    project = db.scalar(
        select(Project).where(Project.id == body.project_id, Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    )
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    clean_slug = "".join(ch.lower() if ch.isalnum() or ch == "-" else "-" for ch in body.slug).strip("-")
    existing_slug = db.scalar(select(PublicProjectPage).where(PublicProjectPage.slug == clean_slug))
    page = db.scalar(select(PublicProjectPage).where(PublicProjectPage.project_id == project.id))
    if existing_slug and (not page or existing_slug.id != page.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slug is already in use")

    if not page:
        page = PublicProjectPage(workspace_id=workspace_id, project_id=project.id, slug=clean_slug, headline=body.headline)
        db.add(page)
        db.flush()

    page.slug = clean_slug
    page.headline = body.headline
    page.description = body.description
    page.is_published = body.is_published
    page.show_repository_link = body.show_repository_link
    page.show_tech_stack = body.show_tech_stack
    page.show_milestones = body.show_milestones
    page.seo_title = body.seo_title
    page.seo_description = body.seo_description

    # Only allow explicitly approved, non-private stories to be attached
    for old in db.scalars(select(PublicStory).where(PublicStory.page_id == page.id)).all():
        db.delete(old)
    for sid in body.public_story_ids:
        st = db.scalar(
            select(Story).where(
                Story.id == sid,
                Story.workspace_id == workspace_id,
                Story.status == "approved",
                Story.is_private.is_(False),
                Story.deleted_at.is_(None),
            )
        )
        if st:
            db.add(PublicStory(page_id=page.id, story_id=st.id, visible=True))

    db.commit()
    db.refresh(page)
    return {
        "page": {
            "id": page.id,
            "slug": page.slug,
            "headline": page.headline,
            "is_published": page.is_published,
        }
    }


@router.get("/public/pages/{slug}")
def view_public_project_page(slug: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Unauthenticated public project journey endpoint. Strictly excludes private repos, notes, and unapproved drafts."""
    page = db.scalar(select(PublicProjectPage).where(PublicProjectPage.slug == slug, PublicProjectPage.is_published.is_(True)))
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Public project page not found")
    project = db.get(Project, page.project_id)
    if not project or project.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project unavailable")

    milestones = []
    if page.show_milestones:
        ms_rows = db.scalars(
            select(ProjectMilestone).where(ProjectMilestone.project_id == project.id).order_by(ProjectMilestone.created_at.desc())
        ).all()
        milestones = [
            {
                "id": m.id,
                "title": m.title,
                "description": m.description,
                "status": m.status,
                "due_date": m.due_date.isoformat() if m.due_date else None,
            }
            for m in ms_rows
        ]

    pub_story_links = db.scalars(
        select(PublicStory).where(PublicStory.page_id == page.id, PublicStory.visible.is_(True))
    ).all()
    story_ids = [l.story_id for l in pub_story_links]
    stories = (
        db.scalars(
            select(Story).where(
                Story.id.in_(story_ids),
                Story.status == "approved",
                Story.is_private.is_(False),
                Story.deleted_at.is_(None),
            )
        ).all()
        if story_ids
        else []
    )

    # Never expose private repository URLs even if show_repository_link is toggled
    safe_repo_url = project.repository_url if (page.show_repository_link and project.visibility == "public") else None

    return {
        "page": {
            "slug": page.slug,
            "headline": page.headline,
            "description": page.description or project.description,
            "seo_title": page.seo_title or page.headline,
            "seo_description": page.seo_description or page.description,
            "project": {
                "name": project.name,
                "category": project.category,
                "status": project.status,
                "website_url": project.website_url,
                "repository_url": safe_repo_url,
                "technologies": project.technologies if page.show_tech_stack else [],
            },
            "milestones": milestones,
            "stories": [
                {
                    "id": s.id,
                    "title": s.title,
                    "summary": s.summary,
                    "confirmed_facts": s.confirmed_facts,
                    "created_at": s.created_at.isoformat(),
                }
                for s in stories
            ],
        }
    }


# ---- BILLING & AI HEALTH ----

@router.get("/billing/plans")
def list_billing_plans(db: Session = Depends(get_db)) -> dict[str, Any]:
    plans = ensure_default_plans(db)
    db.commit()
    ordered = sorted(plans.values(), key=lambda p: p.monthly_price_cents)
    return {
        "plans": [
            {
                "id": p.id,
                "code": p.code,
                "name": p.name,
                "description": p.description,
                "monthly_price_cents": p.monthly_price_cents,
                "max_projects": p.max_projects,
                "max_members": p.max_members,
                "monthly_ai_generations": p.monthly_ai_generations,
                "features": p.features,
            }
            for p in ordered
        ]
    }


@router.get("/workspaces/{workspace_id}/billing")
def workspace_billing(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    plans = ensure_default_plans(db)
    sub = db.scalar(select(Subscription).where(Subscription.workspace_id == workspace_id))
    if not sub:
        sub = Subscription(workspace_id=workspace_id, plan_id=plans["free"].id, provider="none", status="active")
        db.add(sub)
        db.commit()
        db.refresh(sub)
    plan = db.get(SubscriptionPlan, sub.plan_id)
    ai_count = (
        db.scalar(select(func.count(AIUsageRecord.id)).where(AIUsageRecord.workspace_id == workspace_id)) or 0
    )
    proj_count = (
        db.scalar(
            select(func.count(Project.id)).where(
                Project.workspace_id == workspace_id, Project.deleted_at.is_(None), Project.status != "archived"
            )
        )
        or 0
    )
    invoices = db.scalars(select(Invoice).where(Invoice.subscription_id == sub.id)).all()
    return {
        "subscription": {
            "id": sub.id,
            "plan_code": plan.code if plan else "free",
            "plan_name": plan.name if plan else "Free",
            "status": sub.status,
            "is_paid_verified": sub.is_paid_verified,
            "provider": sub.provider,
        },
        "usage": {
            "active_projects": proj_count,
            "max_projects": plan.max_projects if plan else 3,
            "ai_generations_used": ai_count,
            "monthly_ai_generations": plan.monthly_ai_generations if plan else 40,
        },
        "invoices": [
            {
                "id": inv.id,
                "amount_cents": inv.amount_cents,
                "currency": inv.currency,
                "status": inv.status,
                "issued_at": inv.issued_at.isoformat(),
            }
            for inv in invoices
        ],
    }


@router.get("/ai/health")
def ai_health() -> dict[str, Any]:
    return check_ai_provider_health()
