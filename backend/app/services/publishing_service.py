from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models.content import ContentDraft
from app.models.publishing import (
    PublicationAttempt,
    PublicationError,
    PublishedPost,
    ScheduledPost,
)


def schedule_draft(
    db: Session,
    workspace_id: str,
    draft_id: str,
    actor_id: str,
    platform: str,
    scheduled_for: datetime,
    timezone_name: str = "UTC",
    idempotency_key: str | None = None,
) -> ScheduledPost:
    draft = db.scalar(
        select(ContentDraft).where(
            ContentDraft.id == draft_id,
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.deleted_at.is_(None),
        )
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    if draft.status not in ("approved", "scheduled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Draft must be explicitly approved before scheduling or publishing",
        )

    key = idempotency_key or f"{workspace_id}:{draft_id}:{platform}:{scheduled_for.isoformat()}"
    existing = db.scalar(select(ScheduledPost).where(ScheduledPost.idempotency_key == key))
    if existing:
        return existing

    post = ScheduledPost(
        workspace_id=workspace_id,
        draft_id=draft.id,
        platform=platform,
        scheduled_for=scheduled_for,
        timezone=timezone_name,
        status="scheduled",
        idempotency_key=key,
        approved_by=actor_id,
    )
    draft.status = "scheduled"
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


def execute_scheduled_publish(
    db: Session,
    workspace_id: str,
    scheduled_post_id: str,
    simulate_failure: bool = False,
    published_url: str | None = None,
    confirmation_source: str = "user_confirmed",
) -> tuple[ScheduledPost, PublicationAttempt, PublishedPost | None]:
    sched = db.scalar(
        select(ScheduledPost).where(
            ScheduledPost.id == scheduled_post_id,
            ScheduledPost.workspace_id == workspace_id,
        )
    )
    if not sched:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheduled post not found")
    if sched.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot publish a cancelled post")
    if sched.status == "published":
        existing_pub = db.scalar(select(PublishedPost).where(PublishedPost.scheduled_post_id == sched.id))
        last_attempt = db.scalar(
            select(PublicationAttempt)
            .where(PublicationAttempt.scheduled_post_id == sched.id)
            .order_by(PublicationAttempt.created_at.desc())
        )
        return sched, last_attempt, existing_pub  # idempotent

    draft = db.get(ContentDraft, sched.draft_id)
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated draft not found")

    prior_attempts = db.scalars(
        select(PublicationAttempt).where(PublicationAttempt.scheduled_post_id == sched.id)
    ).all()
    retry_count = len(prior_attempts)

    sched.status = "publishing"
    db.flush()

    if simulate_failure:
        attempt = PublicationAttempt(
            scheduled_post_id=sched.id,
            provider=sched.platform,
            status="failed",
            retry_count=retry_count,
            response_metadata={"simulated": True},
            error_message="Provider API returned transient error (503 Service Unavailable)",
        )
        db.add(attempt)
        db.flush()
        db.add(
            PublicationError(
                attempt_id=attempt.id,
                error_code="PROVIDER_UNAVAILABLE",
                error_detail=attempt.error_message or "Publishing failed",
            )
        )
        sched.status = "failed"
        db.commit()
        db.refresh(sched)
        return sched, attempt, None

    attempt = PublicationAttempt(
        scheduled_post_id=sched.id,
        provider=sched.platform,
        status="succeeded",
        retry_count=retry_count,
        response_metadata={"confirmation_source": confirmation_source},
    )
    db.add(attempt)

    pub = PublishedPost(
        workspace_id=workspace_id,
        project_id=draft.project_id,
        draft_id=draft.id,
        scheduled_post_id=sched.id,
        platform=sched.platform,
        title=draft.title,
        body=draft.body,
        published_url=published_url,
        external_post_id=f"{sched.platform}-{uuid.uuid4().hex[:10]}",
        confirmation_source=confirmation_source,
        published_at=utcnow(),
    )
    db.add(pub)
    sched.status = "published"
    draft.status = "published"
    db.commit()
    db.refresh(sched)
    db.refresh(pub)
    return sched, attempt, pub


def mark_draft_manually_published(
    db: Session,
    workspace_id: str,
    draft_id: str,
    platform: str,
    published_url: str | None = None,
) -> PublishedPost:
    draft = db.scalar(
        select(ContentDraft).where(
            ContentDraft.id == draft_id,
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.deleted_at.is_(None),
        )
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    if draft.status not in ("approved", "scheduled", "published"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Approve the draft before marking it as published",
        )
    pub = PublishedPost(
        workspace_id=workspace_id,
        project_id=draft.project_id,
        draft_id=draft.id,
        platform=platform,
        title=draft.title,
        body=draft.body,
        published_url=published_url,
        confirmation_source="user_confirmed",
        published_at=utcnow(),
    )
    draft.status = "published"
    db.add(pub)
    db.commit()
    db.refresh(pub)
    return pub
