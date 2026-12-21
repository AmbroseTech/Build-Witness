from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.database.base import utcnow
from app.database.session import get_db
from app.models.content import ContentDraft, ContentVersion, VoiceProfile, WritingSample
from app.models.identity import User
from app.models.projects import Project
from app.models.publishing import PublicationAttempt, PublishedPost, PublishingAccount, ScheduledPost
from app.models.stories import Story
from app.models.teams import ContentApproval, ContentComment
from app.services.ai_service import (
    CONTENT_MODES,
    PLATFORM_CONFIG,
    analyze_writing_samples,
    check_content_authenticity,
    generate_content,
    transform_draft_content,
)
from app.services.publishing_service import (
    execute_scheduled_publish,
    mark_draft_manually_published,
    schedule_draft,
)

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["content-voice-publishing"])


class VoiceProfileBody(BaseModel):
    name: str = "Primary Voice"
    style_description: str | None = None
    preferred_tone: str = "authentic_technical"
    sentence_length: str = "medium"
    humor_level: str = "subtle"
    technical_depth: str = "balanced"
    formality: str = "conversational"
    language: str = "en"
    preferred_phrases: list[str] = Field(default_factory=list)
    avoided_words: list[str] = Field(default_factory=list)


class WritingSampleBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    platform: str = "x_post"
    content: str = Field(min_length=10)


class GenerateContentBody(BaseModel):
    platform: str = "x_post"
    mode: str = "technical_storytelling"
    tone: str = "authentic_technical"
    content_length: str = "medium"
    project_id: str | None = None
    story_id: str | None = None
    voice_profile_id: str | None = None
    custom_idea: str | None = None
    title: str | None = None


class UpdateDraftBody(BaseModel):
    title: str | None = None
    body: str | None = None
    thread_posts: list[str] | None = None
    platform: str | None = None
    tone: str | None = None
    status: str | None = None
    change_note: str | None = None


class TransformDraftBody(BaseModel):
    action: str  # rewrite, expand, shorten, improve_hook, improve_clarity, change_tone, add_technical_detail, simplify
    target_tone: str | None = None


class SchedulePostBody(BaseModel):
    draft_id: str
    platform: str
    scheduled_for: datetime
    timezone: str = "UTC"
    idempotency_key: str | None = None


class PublishExecuteBody(BaseModel):
    simulate_failure: bool = False
    published_url: str | None = None
    confirmation_source: str = "user_confirmed"


class ManualPublishBody(BaseModel):
    draft_id: str
    platform: str
    published_url: str | None = None


class CommentBody(BaseModel):
    body: str = Field(min_length=1)


# ---- VOICE PROFILES ----

@router.get("/voice-profiles")
def list_voice_profiles(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(select(VoiceProfile).where(VoiceProfile.workspace_id == workspace_id)).all()
    out = []
    for vp in rows:
        samples = db.scalars(select(WritingSample).where(WritingSample.voice_profile_id == vp.id)).all()
        out.append(
            {
                "id": vp.id,
                "name": vp.name,
                "style_description": vp.style_description,
                "preferred_tone": vp.preferred_tone,
                "sentence_length": vp.sentence_length,
                "humor_level": vp.humor_level,
                "technical_depth": vp.technical_depth,
                "formality": vp.formality,
                "language": vp.language,
                "preferred_phrases": vp.preferred_phrases,
                "avoided_words": vp.avoided_words,
                "inferred_analysis": vp.inferred_analysis,
                "samples": [
                    {"id": s.id, "title": s.title, "platform": s.platform, "content": s.content} for s in samples
                ],
            }
        )
    return {"voice_profiles": out}


@router.post("/voice-profiles", status_code=status.HTTP_201_CREATED)
def create_voice_profile(
    workspace_id: str,
    body: VoiceProfileBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    vp = VoiceProfile(workspace_id=workspace_id, user_id=user.id, **body.model_dump())
    db.add(vp)
    db.commit()
    db.refresh(vp)
    return {"voice_profile": {"id": vp.id, "name": vp.name, "preferred_tone": vp.preferred_tone}}


@router.post("/voice-profiles/{profile_id}/samples", status_code=status.HTTP_201_CREATED)
def add_writing_sample(
    workspace_id: str,
    profile_id: str,
    body: WritingSampleBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    vp = db.scalar(select(VoiceProfile).where(VoiceProfile.id == profile_id, VoiceProfile.workspace_id == workspace_id))
    if not vp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Voice profile not found")
    sample = WritingSample(voice_profile_id=vp.id, title=body.title, platform=body.platform, content=body.content)
    db.add(sample)
    db.flush()
    all_samples = db.scalars(select(WritingSample).where(WritingSample.voice_profile_id == vp.id)).all()
    vp.inferred_analysis = analyze_writing_samples(all_samples)
    db.commit()
    return {"sample": {"id": sample.id, "title": sample.title}, "inferred_analysis": vp.inferred_analysis}


@router.post("/voice-profiles/{profile_id}/reset")
def reset_voice_profile(
    workspace_id: str,
    profile_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="contributor")
    vp = db.scalar(select(VoiceProfile).where(VoiceProfile.id == profile_id, VoiceProfile.workspace_id == workspace_id))
    if not vp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Voice profile not found")
    vp.preferred_tone = "authentic_technical"
    vp.sentence_length = "medium"
    vp.humor_level = "subtle"
    vp.technical_depth = "balanced"
    vp.formality = "conversational"
    vp.preferred_phrases = []
    vp.avoided_words = []
    vp.inferred_analysis = {}
    db.commit()
    return {"status": "reset"}


# ---- CONTENT STUDIO ----

def _serialize_draft(d: ContentDraft) -> dict[str, Any]:
    plat = PLATFORM_CONFIG.get(d.platform, {"label": d.platform, "max_chars": 3000, "is_thread": False})
    return {
        "id": d.id,
        "workspace_id": d.workspace_id,
        "project_id": d.project_id,
        "story_id": d.story_id,
        "voice_profile_id": d.voice_profile_id,
        "title": d.title,
        "body": d.body,
        "thread_posts": d.thread_posts,
        "platform": d.platform,
        "platform_meta": plat,
        "mode": d.mode,
        "tone": d.tone,
        "content_length": d.content_length,
        "status": d.status,
        "current_version": d.current_version,
        "char_count": len(d.body),
        "word_count": len(d.body.split()),
        "evidence_refs": d.evidence_refs,
        "quality_report": d.quality_report,
        "updated_at": d.updated_at.isoformat(),
    }


@router.get("/content/meta")
def content_meta(workspace_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    return {"platforms": PLATFORM_CONFIG, "modes": CONTENT_MODES}


@router.get("/content/drafts")
def list_drafts(
    workspace_id: str,
    platform: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    stmt = select(ContentDraft).where(ContentDraft.workspace_id == workspace_id, ContentDraft.deleted_at.is_(None))
    if platform:
        stmt = stmt.where(ContentDraft.platform == platform)
    if status_filter:
        stmt = stmt.where(ContentDraft.status == status_filter)
    rows = db.scalars(stmt.order_by(ContentDraft.updated_at.desc())).all()
    return {"drafts": [_serialize_draft(d) for d in rows]}


@router.post("/content/generate", status_code=status.HTTP_201_CREATED)
def generate_draft(
    workspace_id: str,
    body: GenerateContentBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    project = (
        db.scalar(select(Project).where(Project.id == body.project_id, Project.workspace_id == workspace_id))
        if body.project_id
        else None
    )
    story = (
        db.scalar(select(Story).where(Story.id == body.story_id, Story.workspace_id == workspace_id))
        if body.story_id
        else None
    )
    voice = (
        db.scalar(select(VoiceProfile).where(VoiceProfile.id == body.voice_profile_id, VoiceProfile.workspace_id == workspace_id))
        if body.voice_profile_id
        else None
    )

    generated_body, thread_posts, ai_resp = generate_content(
        db=db,
        workspace_id=workspace_id,
        user_id=user.id,
        platform=body.platform,
        mode=body.mode,
        tone=body.tone,
        content_length=body.content_length,
        project=project,
        story=story,
        voice=voice,
        custom_idea=body.custom_idea,
    )
    evidence_refs = [{"label": f, "kind": "confirmed_fact"} for f in (story.confirmed_facts if story else [])]
    quality = check_content_authenticity(generated_body, evidence_refs)
    title = body.title or (story.title if story else (body.custom_idea or f"{body.platform} draft"))[:300]

    draft = ContentDraft(
        workspace_id=workspace_id,
        project_id=project.id if project else (story.project_id if story else None),
        story_id=story.id if story else None,
        voice_profile_id=voice.id if voice else None,
        author_id=user.id,
        title=title,
        body=generated_body,
        thread_posts=thread_posts,
        platform=body.platform,
        mode=body.mode,
        tone=body.tone,
        content_length=body.content_length,
        status="draft",
        current_version=1,
        evidence_refs=evidence_refs,
        quality_report=quality,
    )
    db.add(draft)
    db.flush()
    db.add(
        ContentVersion(
            draft_id=draft.id,
            version_number=1,
            title=draft.title,
            body=draft.body,
            thread_posts=draft.thread_posts,
            change_note=f"Generated via {ai_resp.provider}/{ai_resp.model_name}",
            created_by=user.id,
        )
    )
    db.commit()
    db.refresh(draft)
    return {"draft": _serialize_draft(draft), "ai_provider": ai_resp.provider, "model": ai_resp.model_name}


@router.patch("/content/drafts/{draft_id}")
def update_draft(
    workspace_id: str,
    draft_id: str,
    body: UpdateDraftBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    draft = db.scalar(
        select(ContentDraft).where(
            ContentDraft.id == draft_id, ContentDraft.workspace_id == workspace_id, ContentDraft.deleted_at.is_(None)
        )
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    content_changed = (body.body is not None and body.body != draft.body) or (
        body.title is not None and body.title != draft.title
    )
    if body.title is not None:
        draft.title = body.title
    if body.body is not None:
        draft.body = body.body
    if body.thread_posts is not None:
        draft.thread_posts = body.thread_posts
    if body.platform is not None:
        draft.platform = body.platform
    if body.tone is not None:
        draft.tone = body.tone
    if body.status is not None:
        draft.status = body.status

    draft.quality_report = check_content_authenticity(draft.body, draft.evidence_refs)

    if content_changed:
        draft.current_version += 1
        db.add(
            ContentVersion(
                draft_id=draft.id,
                version_number=draft.current_version,
                title=draft.title,
                body=draft.body,
                thread_posts=draft.thread_posts,
                change_note=body.change_note or "Manual edit",
                created_by=user.id,
            )
        )
    db.commit()
    db.refresh(draft)
    return {"draft": _serialize_draft(draft)}


@router.get("/content/drafts/{draft_id}/versions")
def draft_versions(
    workspace_id: str,
    draft_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    draft = db.scalar(select(ContentDraft).where(ContentDraft.id == draft_id, ContentDraft.workspace_id == workspace_id))
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    rows = db.scalars(
        select(ContentVersion).where(ContentVersion.draft_id == draft.id).order_by(ContentVersion.version_number.desc())
    ).all()
    return {
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "title": v.title,
                "body": v.body,
                "change_note": v.change_note,
                "created_at": v.created_at.isoformat(),
            }
            for v in rows
        ]
    }


@router.post("/content/drafts/{draft_id}/transform")
def transform_draft(
    workspace_id: str,
    draft_id: str,
    body: TransformDraftBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    draft = db.scalar(select(ContentDraft).where(ContentDraft.id == draft_id, ContentDraft.workspace_id == workspace_id))
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    new_body = transform_draft_content(draft.body, body.action, body.target_tone)
    draft.body = new_body
    draft.current_version += 1
    draft.quality_report = check_content_authenticity(draft.body, draft.evidence_refs)
    db.add(
        ContentVersion(
            draft_id=draft.id,
            version_number=draft.current_version,
            title=draft.title,
            body=draft.body,
            thread_posts=draft.thread_posts,
            change_note=f"AI editor action: {body.action}",
            created_by=user.id,
        )
    )
    db.commit()
    db.refresh(draft)
    return {"draft": _serialize_draft(draft)}


@router.post("/content/drafts/{draft_id}/approve")
def approve_draft(
    workspace_id: str,
    draft_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    draft = db.scalar(select(ContentDraft).where(ContentDraft.id == draft_id, ContentDraft.workspace_id == workspace_id))
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    draft.status = "approved"
    db.add(
        ContentApproval(
            workspace_id=workspace_id,
            draft_id=draft.id,
            requested_by=draft.author_id,
            reviewer_id=user.id,
            status="approved",
        )
    )
    db.commit()
    return {"draft": _serialize_draft(draft)}


@router.post("/content/drafts/{draft_id}/comments", status_code=status.HTTP_201_CREATED)
def add_draft_comment(
    workspace_id: str,
    draft_id: str,
    body: CommentBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    comment = ContentComment(workspace_id=workspace_id, draft_id=draft_id, author_id=user.id, body=body.body)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return {"comment": {"id": comment.id, "body": comment.body, "created_at": comment.created_at.isoformat()}}


# ---- PUBLISHING & CALENDAR ----

@router.get("/publishing/overview")
def publishing_overview(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    scheduled = db.scalars(
        select(ScheduledPost)
        .where(ScheduledPost.workspace_id == workspace_id)
        .order_by(ScheduledPost.scheduled_for.asc())
    ).all()
    published = db.scalars(
        select(PublishedPost)
        .where(PublishedPost.workspace_id == workspace_id)
        .order_by(PublishedPost.published_at.desc())
        .limit(50)
    ).all()
    accounts = db.scalars(select(PublishingAccount).where(PublishingAccount.workspace_id == workspace_id)).all()

    sched_out = []
    for s in scheduled:
        draft = db.get(ContentDraft, s.draft_id)
        attempts = db.scalars(select(PublicationAttempt).where(PublicationAttempt.scheduled_post_id == s.id)).all()
        sched_out.append(
            {
                "id": s.id,
                "draft_id": s.draft_id,
                "draft_title": draft.title if draft else "Draft",
                "platform": s.platform,
                "scheduled_for": s.scheduled_for.isoformat(),
                "timezone": s.timezone,
                "status": s.status,
                "attempt_count": len(attempts),
                "last_error": attempts[-1].error_message if attempts and attempts[-1].status == "failed" else None,
            }
        )

    return {
        "accounts": [
            {"id": a.id, "platform": a.platform, "account_label": a.account_label, "status": a.status} for a in accounts
        ],
        "scheduled": sched_out,
        "published": [
            {
                "id": p.id,
                "draft_id": p.draft_id,
                "platform": p.platform,
                "title": p.title,
                "published_url": p.published_url,
                "confirmation_source": p.confirmation_source,
                "published_at": p.published_at.isoformat(),
            }
            for p in published
        ],
    }


@router.post("/publishing/schedule", status_code=status.HTTP_201_CREATED)
def schedule_post_endpoint(
    workspace_id: str,
    body: SchedulePostBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    post = schedule_draft(
        db,
        workspace_id=workspace_id,
        draft_id=body.draft_id,
        actor_id=user.id,
        platform=body.platform,
        scheduled_for=body.scheduled_for,
        timezone_name=body.timezone,
        idempotency_key=body.idempotency_key,
    )
    return {
        "scheduled_post": {
            "id": post.id,
            "draft_id": post.draft_id,
            "platform": post.platform,
            "scheduled_for": post.scheduled_for.isoformat(),
            "status": post.status,
        }
    }


@router.post("/publishing/scheduled/{scheduled_post_id}/execute")
def execute_publish_endpoint(
    workspace_id: str,
    scheduled_post_id: str,
    body: PublishExecuteBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    sched, attempt, pub = execute_scheduled_publish(
        db,
        workspace_id=workspace_id,
        scheduled_post_id=scheduled_post_id,
        simulate_failure=body.simulate_failure,
        published_url=body.published_url,
        confirmation_source=body.confirmation_source,
    )
    return {
        "scheduled_post": {"id": sched.id, "status": sched.status},
        "attempt": {
            "id": attempt.id,
            "status": attempt.status,
            "retry_count": attempt.retry_count,
            "error_message": attempt.error_message,
        }
        if attempt
        else None,
        "published_post": {
            "id": pub.id,
            "platform": pub.platform,
            "published_url": pub.published_url,
            "confirmation_source": pub.confirmation_source,
        }
        if pub
        else None,
    }


@router.post("/publishing/scheduled/{scheduled_post_id}/cancel")
def cancel_scheduled_post(
    workspace_id: str,
    scheduled_post_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    sched = db.scalar(
        select(ScheduledPost).where(ScheduledPost.id == scheduled_post_id, ScheduledPost.workspace_id == workspace_id)
    )
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled post not found")
    sched.status = "cancelled"
    db.commit()
    return {"scheduled_post": {"id": sched.id, "status": sched.status}}


@router.post("/publishing/manual", status_code=status.HTTP_201_CREATED)
def manual_publish_endpoint(
    workspace_id: str,
    body: ManualPublishBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    pub = mark_draft_manually_published(db, workspace_id, body.draft_id, body.platform, body.published_url)
    return {
        "published_post": {
            "id": pub.id,
            "platform": pub.platform,
            "published_url": pub.published_url,
            "confirmation_source": pub.confirmation_source,
            "published_at": pub.published_at.isoformat(),
        }
    }
