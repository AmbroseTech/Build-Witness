from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import check_ws, get_current_user
from app.database.base import utcnow
from app.database.session import get_db
from app.models.activities import ActivityEvent, ActivityEvidence
from app.models.identity import User
from app.models.journal import JournalEntry, JournalTag
from app.models.stories import Story, StoryEvent, StoryEvidence, StoryScore
from app.services.activity_service import create_manual_activity, group_related_activities
from app.services.story_service import convert_story_to_journal, discover_stories, review_story

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["activities-stories-journal"])


class ManualActivityBody(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    event_type: str = "manual_update"
    project_id: str | None = None
    source_url: str | None = None
    visibility: str = "private"
    metadata: dict[str, Any] = Field(default_factory=dict)
    evidence: list[dict[str, Any]] = Field(default_factory=list)


class ActivityUpdateBody(BaseModel):
    title: str | None = None
    description: str | None = None
    visibility: str | None = None
    group_id: str | None = None


class StoryUpdateBody(BaseModel):
    title: str | None = None
    summary: str | None = None
    user_context: str | None = None
    is_private: bool | None = None
    narrative_angle: str | None = None


class StoryReviewBody(BaseModel):
    decision: str
    notes: str | None = None


class JournalCreateBody(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    body_markdown: str = Field(min_length=1)
    entry_type: str = "daily_summary"
    entry_date: date | None = None
    project_id: str | None = None
    visibility: str = "private"
    tags: list[str] = Field(default_factory=list)


class JournalUpdateBody(BaseModel):
    title: str | None = None
    body_markdown: str | None = None
    entry_type: str | None = None
    visibility: str | None = None


# ---- ACTIVITIES ----

@router.get("/activities")
def list_activities(
    workspace_id: str,
    project_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    source: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    stmt = select(ActivityEvent).where(ActivityEvent.workspace_id == workspace_id, ActivityEvent.deleted_at.is_(None))
    if project_id:
        stmt = stmt.where(ActivityEvent.project_id == project_id)
    if event_type:
        stmt = stmt.where(ActivityEvent.event_type == event_type)
    if source:
        stmt = stmt.where(ActivityEvent.source_integration == source)
    if q:
        stmt = stmt.where(ActivityEvent.title.ilike(f"%{q.strip()}%"))
    rows = db.scalars(stmt.order_by(ActivityEvent.event_timestamp.desc()).offset(offset).limit(limit)).all()
    return {
        "activities": [
            {
                "id": a.id,
                "project_id": a.project_id,
                "group_id": a.group_id,
                "source_integration": a.source_integration,
                "event_type": a.event_type,
                "title": a.title,
                "description": a.description,
                "actor": a.actor,
                "event_timestamp": a.event_timestamp.isoformat(),
                "source_url": a.source_url,
                "related_entity": a.related_entity,
                "visibility": a.visibility,
                "processing_status": a.processing_status,
            }
            for a in rows
        ]
    }


@router.post("/activities", status_code=status.HTTP_201_CREATED)
def add_manual_activity(
    workspace_id: str,
    body: ManualActivityBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    ev = create_manual_activity(
        db,
        workspace_id=workspace_id,
        actor=user.name,
        title=body.title,
        description=body.description,
        event_type=body.event_type,
        project_id=body.project_id,
        source_url=body.source_url,
        metadata=body.metadata,
        visibility=body.visibility,
        evidence_items=body.evidence,
    )
    return {
        "activity": {
            "id": ev.id,
            "event_type": ev.event_type,
            "title": ev.title,
            "description": ev.description,
            "source_integration": ev.source_integration,
            "event_timestamp": ev.event_timestamp.isoformat(),
        }
    }


@router.patch("/activities/{activity_id}")
def update_activity(
    workspace_id: str,
    activity_id: str,
    body: ActivityUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    ev = db.scalar(
        select(ActivityEvent).where(
            ActivityEvent.id == activity_id, ActivityEvent.workspace_id == workspace_id, ActivityEvent.deleted_at.is_(None)
        )
    )
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(ev, k, v)
    db.commit()
    return {"activity": {"id": ev.id, "title": ev.title, "visibility": ev.visibility, "group_id": ev.group_id}}


@router.delete("/activities/{activity_id}")
def delete_activity(
    workspace_id: str,
    activity_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="editor")
    ev = db.scalar(
        select(ActivityEvent).where(ActivityEvent.id == activity_id, ActivityEvent.workspace_id == workspace_id)
    )
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    ev.deleted_at = utcnow()
    db.commit()
    return {"status": "deleted"}


@router.post("/activities/group")
def group_activities_endpoint(
    workspace_id: str,
    project_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    groups = group_related_activities(db, workspace_id, project_id=project_id)
    return {"groups": [{"id": g.id, "title": g.title, "summary": g.summary} for g in groups]}


# ---- STORIES ----

def _serialize_story(db: Session, s: Story) -> dict[str, Any]:
    score_row = db.scalar(select(StoryScore).where(StoryScore.story_id == s.id))
    links = db.scalars(select(StoryEvent).where(StoryEvent.story_id == s.id)).all()
    evidence = db.scalars(select(StoryEvidence).where(StoryEvidence.story_id == s.id)).all()
    return {
        "id": s.id,
        "workspace_id": s.workspace_id,
        "project_id": s.project_id,
        "title": s.title,
        "summary": s.summary,
        "user_context": s.user_context,
        "confirmed_facts": s.confirmed_facts,
        "ai_interpretation": s.ai_interpretation,
        "potential_audience": s.potential_audience,
        "narrative_angle": s.narrative_angle,
        "recommended_platform": s.recommended_platform,
        "recommended_formats": s.recommended_formats,
        "score": s.score,
        "score_explanation": s.score_explanation,
        "confidence_level": s.confidence_level,
        "status": s.status,
        "is_private": s.is_private,
        "related_activity_count": len(links),
        "score_breakdown": {
            "significance": score_row.significance,
            "user_impact": score_row.user_impact,
            "technical_complexity": score_row.technical_complexity,
            "novelty": score_row.novelty,
            "learning_value": score_row.learning_value,
            "relatability": score_row.relatability,
            "visual_potential": score_row.visual_potential,
            "goal_relevance": score_row.goal_relevance,
            "evidence_quality": score_row.evidence_quality,
        }
        if score_row
        else None,
        "evidence": [
            {"id": e.id, "kind": e.evidence_kind, "label": e.label, "url": e.url, "details": e.details}
            for e in evidence
        ],
        "created_at": s.created_at.isoformat(),
    }


@router.post("/stories/discover")
def run_story_discovery(
    workspace_id: str,
    project_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    stories = discover_stories(db, workspace_id, project_id=project_id)
    return {"discovered_count": len(stories), "stories": [_serialize_story(db, s) for s in stories]}


@router.get("/stories")
def list_stories(
    workspace_id: str,
    status_filter: str | None = Query(default=None, alias="status"),
    project_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    stmt = select(Story).where(Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
    if status_filter:
        stmt = stmt.where(Story.status == status_filter)
    if project_id:
        stmt = stmt.where(Story.project_id == project_id)
    rows = db.scalars(stmt.order_by(Story.score.desc())).all()
    return {"stories": [_serialize_story(db, s) for s in rows]}


@router.get("/stories/{story_id}")
def get_story(
    workspace_id: str,
    story_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    story = db.scalar(
        select(Story).where(Story.id == story_id, Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
    )
    if not story:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    return {"story": _serialize_story(db, story)}


@router.patch("/stories/{story_id}")
def update_story(
    workspace_id: str,
    story_id: str,
    body: StoryUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    story = db.scalar(
        select(Story).where(Story.id == story_id, Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
    )
    if not story:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Story not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(story, k, v)
    db.commit()
    db.refresh(story)
    return {"story": _serialize_story(db, story)}


@router.post("/stories/{story_id}/review")
def review_story_endpoint(
    workspace_id: str,
    story_id: str,
    body: StoryReviewBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="editor")
    story = review_story(db, workspace_id, story_id, user.id, body.decision, body.notes)
    return {"story": _serialize_story(db, story)}


@router.post("/stories/{story_id}/to-journal", status_code=status.HTTP_201_CREATED)
def story_to_journal(
    workspace_id: str,
    story_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    entry = convert_story_to_journal(db, workspace_id, story_id, user.id)
    return {"entry": {"id": entry.id, "title": entry.title, "entry_date": entry.entry_date.isoformat()}}


# ---- BUILD JOURNAL ----

@router.get("/journal")
def list_journal(
    workspace_id: str,
    project_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    stmt = select(JournalEntry).where(JournalEntry.workspace_id == workspace_id, JournalEntry.deleted_at.is_(None))
    if project_id:
        stmt = stmt.where(JournalEntry.project_id == project_id)
    rows = db.scalars(stmt.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())).all()
    result = []
    for e in rows:
        tags = [t.name for t in db.scalars(select(JournalTag).where(JournalTag.entry_id == e.id)).all()]
        result.append(
            {
                "id": e.id,
                "project_id": e.project_id,
                "title": e.title,
                "body_markdown": e.body_markdown,
                "entry_type": e.entry_type,
                "entry_date": e.entry_date.isoformat(),
                "visibility": e.visibility,
                "tags": tags,
            }
        )
    return {"entries": result}


@router.post("/journal", status_code=status.HTTP_201_CREATED)
def create_journal_entry(
    workspace_id: str,
    body: JournalCreateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    entry = JournalEntry(
        workspace_id=workspace_id,
        project_id=body.project_id,
        author_id=user.id,
        title=body.title,
        body_markdown=body.body_markdown,
        entry_type=body.entry_type,
        entry_date=body.entry_date or date.today(),
        visibility=body.visibility,
    )
    db.add(entry)
    db.flush()
    for tag in set(t.strip().lower() for t in body.tags if t.strip()):
        db.add(JournalTag(entry_id=entry.id, name=tag[:64]))
    db.commit()
    db.refresh(entry)
    return {"entry": {"id": entry.id, "title": entry.title, "entry_date": entry.entry_date.isoformat(), "body_markdown": entry.body_markdown}}


@router.patch("/journal/{entry_id}")
def update_journal_entry(
    workspace_id: str,
    entry_id: str,
    body: JournalUpdateBody,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    entry = db.scalar(
        select(JournalEntry).where(
            JournalEntry.id == entry_id, JournalEntry.workspace_id == workspace_id, JournalEntry.deleted_at.is_(None)
        )
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journal entry not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(entry, k, v)
    db.commit()
    return {"entry": {"id": entry.id, "title": entry.title, "body_markdown": entry.body_markdown}}


@router.delete("/journal/{entry_id}")
def delete_journal_entry(
    workspace_id: str,
    entry_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    check_ws(db, workspace_id, user, min_role="contributor")
    entry = db.scalar(
        select(JournalEntry).where(JournalEntry.id == entry_id, JournalEntry.workspace_id == workspace_id)
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Journal entry not found")
    entry.deleted_at = utcnow()
    db.commit()
    return {"status": "deleted"}


@router.post("/journal/generate-summary", status_code=status.HTTP_201_CREATED)
def generate_journal_summary(
    workspace_id: str,
    period: str = Query(default="weekly"),
    project_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="contributor")
    days = 1 if period == "daily" else (30 if period == "monthly" else 7)
    cutoff = utcnow() - timedelta(days=days)
    stmt = select(ActivityEvent).where(
        ActivityEvent.workspace_id == workspace_id,
        ActivityEvent.deleted_at.is_(None),
        ActivityEvent.event_timestamp >= cutoff,
    )
    if project_id:
        stmt = stmt.where(ActivityEvent.project_id == project_id)
    events = db.scalars(stmt.order_by(ActivityEvent.event_timestamp.desc()).limit(30)).all()
    lines = [f"- [{e.event_type}] {e.title}" for e in events] or ["- No captured events in this period yet."]
    body_md = f"## {period.capitalize()} Build Summary ({date.today().isoformat()})\n\n" + "\n".join(lines)
    entry = JournalEntry(
        workspace_id=workspace_id,
        project_id=project_id,
        author_id=user.id,
        title=f"{period.capitalize()} Build Summary — {date.today().isoformat()}",
        body_markdown=body_md,
        entry_type=f"{period}_summary",
        entry_date=date.today(),
        visibility="private",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"entry": {"id": entry.id, "title": entry.title, "body_markdown": entry.body_markdown}}


@router.get("/journal/export")
def export_journal(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    check_ws(db, workspace_id, user, min_role="viewer")
    rows = db.scalars(
        select(JournalEntry)
        .where(JournalEntry.workspace_id == workspace_id, JournalEntry.deleted_at.is_(None))
        .order_by(JournalEntry.entry_date.desc())
    ).all()
    markdown = "\n\n---\n\n".join(
        f"# {e.title} ({e.entry_date.isoformat()})\n\n{e.body_markdown}" for e in rows
    )
    return {"count": len(rows), "markdown": markdown}
