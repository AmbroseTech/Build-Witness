from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activities import ActivityEvent
from app.models.analytics import AnalyticsRecord
from app.models.content import ContentDraft
from app.models.projects import Project
from app.models.stories import Story
from app.models.strategist import AssistantConversation, AssistantMessage, AssistantSource
from app.services.ai_service import _call_external_llm


def send_strategist_message(
    db: Session,
    workspace_id: str,
    conversation: AssistantConversation,
    user_message: str,
) -> tuple[AssistantMessage, list[AssistantSource]]:
    db.add(AssistantMessage(conversation_id=conversation.id, role="user", content=user_message))
    db.flush()

    proj_q = select(Project).where(Project.workspace_id == workspace_id, Project.deleted_at.is_(None))
    if conversation.project_id:
        proj_q = proj_q.where(Project.id == conversation.project_id)
    projects = db.scalars(proj_q.limit(5)).all()

    act_q = select(ActivityEvent).where(ActivityEvent.workspace_id == workspace_id, ActivityEvent.deleted_at.is_(None))
    if conversation.project_id:
        act_q = act_q.where(ActivityEvent.project_id == conversation.project_id)
    activities = db.scalars(act_q.order_by(ActivityEvent.event_timestamp.desc()).limit(6)).all()

    stories = db.scalars(
        select(Story)
        .where(Story.workspace_id == workspace_id, Story.deleted_at.is_(None))
        .order_by(Story.score.desc())
        .limit(5)
    ).all()

    drafts = db.scalars(
        select(ContentDraft)
        .where(
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.status.in_(["draft", "awaiting_approval", "approved"]),
            ContentDraft.deleted_at.is_(None),
        )
        .limit(5)
    ).all()

    analytics = db.scalars(
        select(AnalyticsRecord)
        .where(AnalyticsRecord.workspace_id == workspace_id)
        .order_by(AnalyticsRecord.engagement_rate.desc())
        .limit(3)
    ).all()

    sources_payload: list[tuple[str, str, str]] = []
    for p in projects[:2]:
        sources_payload.append(("project", p.id, f"Project: {p.name}"))
    for s in stories[:2]:
        sources_payload.append(("story", s.id, f"Story ({s.status}): {s.title}"))
    for a in activities[:2]:
        sources_payload.append(("activity", a.id, f"Activity: {a.title}"))

    context_lines = [
        f"Projects ({len(projects)}): " + (", ".join(p.name for p in projects) or "None"),
        f"Recent Activities ({len(activities)}): " + ("; ".join(a.title for a in activities) or "None"),
        f"Stories ({len(stories)}): " + ("; ".join(f"{s.title} [{s.status}, score {s.score}]" for s in stories) or "None"),
        f"Unpublished Drafts ({len(drafts)}): " + ("; ".join(d.title for d in drafts) or "None"),
        f"Top Recorded Analytics ({len(analytics)}): "
        + ("; ".join(f"{r.post_title} ({r.platform}, {r.impressions} imp, {r.engagement_rate}% ER)" for r in analytics) or "No analytics imported yet"),
    ]

    llm = _call_external_llm(
        "You are BuildWitness AI Strategist. Answer using ONLY the workspace context below. "
        "If data is missing, state clearly what is missing. Never invent metrics.",
        "Workspace context:\n" + "\n".join(context_lines) + f"\n\nUser question: {user_message}",
    )

    if llm:
        reply_text = llm.text
        provider = llm.provider
    else:
        provider = "fallback"
        sections: list[str] = ["Based on your current BuildWitness workspace data:"]
        if stories:
            top = stories[0]
            sections.append(
                f"1. **Top story to share next**: \"{top.title}\" (status: {top.status}, heuristic score: {top.score}/100, recommended: {top.recommended_platform})."
            )
        elif activities:
            sections.append(
                f"1. **Recent activity ready for story discovery**: \"{activities[0].title}\" ({len(activities)} recent event(s) captured). Run Story Discovery to turn these into a grounded story."
            )
        else:
            sections.append(
                "1. **No activity captured yet**: Connect GitHub or log a manual build update so I can recommend specific stories."
            )

        if drafts:
            sections.append(
                f"2. **Unpublished drafts needing attention ({len(drafts)})**: "
                + ", ".join(f"\"{d.title}\" ({d.status})" for d in drafts[:3])
                + "."
            )
        if analytics:
            best = analytics[0]
            sections.append(
                f"3. **Best recorded post**: \"{best.post_title}\" on {best.platform} ({best.impressions} impressions, {best.engagement_rate}% engagement, source: {best.metric_source})."
            )
        else:
            sections.append(
                "3. **Analytics**: No performance data imported yet. Upload a CSV in Analytics to unlock data-backed recommendations."
            )
        reply_text = "\n\n".join(sections)

    assistant_msg = AssistantMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=reply_text,
        provider=provider,
    )
    db.add(assistant_msg)
    db.flush()

    created_sources: list[AssistantSource] = []
    for stype, sid, label in sources_payload:
        src = AssistantSource(message_id=assistant_msg.id, source_type=stype, source_id=sid, label=label[:250])
        db.add(src)
        created_sources.append(src)

    db.commit()
    db.refresh(assistant_msg)
    return assistant_msg, created_sources
