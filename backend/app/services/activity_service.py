from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.integrations.adapters import NormalizedRawEvent
from app.models.activities import ActivityEvent, ActivityEvidence, ActivityGroup

CANONICAL_EVENT_TYPES = {
    "code_commit",
    "pull_request_opened",
    "pull_request_merged",
    "issue_created",
    "issue_resolved",
    "release_published",
    "feature_completed",
    "bug_fixed",
    "milestone_completed",
    "manual_update",
    "project_launched",
    "design_update",
    "learning_note",
}


def normalize_event_type(raw_type: str, title: str = "") -> str:
    lower_type = (raw_type or "").lower().strip()
    lower_title = (title or "").lower()
    if lower_type in CANONICAL_EVENT_TYPES:
        if lower_type == "code_commit":
            if re.search(r"\b(fix|bug|hotfix|patch|resolve)\b", lower_title):
                return "bug_fixed"
            if re.search(r"\b(feat|feature|launch|ship)\b", lower_title):
                return "feature_completed"
        return lower_type
    if "release" in lower_type or "tag" in lower_type:
        return "release_published"
    if "merge" in lower_type:
        return "pull_request_merged"
    if "pr" in lower_type or "pull" in lower_type:
        return "pull_request_opened"
    if "issue" in lower_type and ("close" in lower_type or "resolve" in lower_type):
        return "issue_resolved"
    if "issue" in lower_type:
        return "issue_created"
    return "manual_update"


def compute_dedup_hash(
    workspace_id: str,
    source_integration: str,
    external_id: str | None,
    title: str,
    event_timestamp: datetime,
) -> str:
    if external_id:
        raw = f"{workspace_id}:{source_integration}:{external_id}"
    else:
        bucket = event_timestamp.strftime("%Y-%m-%dT%H:%M")
        raw = f"{workspace_id}:{source_integration}:{title.strip().lower()}:{bucket}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ingest_normalized_events(
    db: Session,
    workspace_id: str,
    project_id: str | None,
    source_integration: str,
    events: list[NormalizedRawEvent],
    visibility: str = "private",
) -> tuple[list[ActivityEvent], int]:
    created: list[ActivityEvent] = []
    deduplicated = 0

    for ev in events:
        dedup_hash = compute_dedup_hash(
            workspace_id=workspace_id,
            source_integration=source_integration,
            external_id=ev.external_id,
            title=ev.title,
            event_timestamp=ev.event_timestamp,
        )
        existing = db.scalar(
            select(ActivityEvent).where(
                ActivityEvent.workspace_id == workspace_id,
                ActivityEvent.source_integration == source_integration,
                ActivityEvent.dedup_hash == dedup_hash,
            )
        )
        if existing:
            deduplicated += 1
            continue

        canonical_type = normalize_event_type(ev.event_type, ev.title)
        row = ActivityEvent(
            workspace_id=workspace_id,
            project_id=project_id,
            source_integration=source_integration,
            external_id=ev.external_id,
            dedup_hash=dedup_hash,
            event_type=canonical_type,
            title=ev.title[:320],
            description=ev.description,
            actor=ev.actor,
            event_timestamp=ev.event_timestamp,
            source_url=ev.source_url,
            related_entity=ev.related_entity,
            metadata_json=ev.metadata,
            visibility=visibility,
            processing_status="normalized",
        )
        db.add(row)
        db.flush()

        for item in ev.evidence:
            db.add(
                ActivityEvidence(
                    activity_id=row.id,
                    evidence_type=str(item.get("type", "link"))[:48],
                    label=str(item.get("label", "Evidence"))[:240],
                    url=item.get("url"),
                    excerpt=item.get("excerpt"),
                    is_verified=True,
                )
            )
        created.append(row)

    db.commit()
    return created, deduplicated


def create_manual_activity(
    db: Session,
    workspace_id: str,
    actor: str,
    title: str,
    description: str | None = None,
    event_type: str = "manual_update",
    project_id: str | None = None,
    source_url: str | None = None,
    metadata: dict[str, Any] | None = None,
    visibility: str = "private",
    evidence_items: list[dict[str, Any]] | None = None,
) -> ActivityEvent:
    now = utcnow()
    canonical_type = normalize_event_type(event_type, title)
    dedup_hash = hashlib.sha256(
        f"{workspace_id}:manual:{title}:{now.isoformat()}".encode("utf-8")
    ).hexdigest()
    ev = ActivityEvent(
        workspace_id=workspace_id,
        project_id=project_id,
        source_integration="manual",
        external_id=None,
        dedup_hash=dedup_hash,
        event_type=canonical_type,
        title=title.strip()[:320],
        description=description,
        actor=actor,
        event_timestamp=now,
        source_url=source_url,
        metadata_json=metadata or {},
        visibility=visibility,
        processing_status="normalized",
    )
    db.add(ev)
    db.flush()
    for item in evidence_items or []:
        db.add(
            ActivityEvidence(
                activity_id=ev.id,
                evidence_type=str(item.get("type", "note"))[:48],
                label=str(item.get("label", "Manual note"))[:240],
                url=item.get("url"),
                excerpt=item.get("excerpt"),
                is_verified=False,
            )
        )
    db.commit()
    db.refresh(ev)
    return ev


def _token_set(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "update", "add"}
    return {w for w in words if w not in stop}


def group_related_activities(
    db: Session,
    workspace_id: str,
    project_id: str | None = None,
    window_hours: int = 72,
) -> list[ActivityGroup]:
    query = select(ActivityEvent).where(
        ActivityEvent.workspace_id == workspace_id,
        ActivityEvent.deleted_at.is_(None),
        ActivityEvent.group_id.is_(None),
    )
    if project_id:
        query = query.where(ActivityEvent.project_id == project_id)
    events = db.scalars(query.order_by(ActivityEvent.event_timestamp.asc())).all()
    if not events:
        return []

    clusters: list[list[ActivityEvent]] = []
    for ev in events:
        placed = False
        ev_tokens = _token_set(f"{ev.title} {ev.description or ''}")
        for cluster in clusters:
            anchor = cluster[-1]
            same_project = anchor.project_id == ev.project_id
            delta = abs((ev.event_timestamp - anchor.event_timestamp).total_seconds())
            within_window = delta <= window_hours * 3600
            same_entity = bool(ev.related_entity and anchor.related_entity and ev.related_entity == anchor.related_entity)
            anchor_tokens = _token_set(f"{anchor.title} {anchor.description or ''}")
            overlap = len(ev_tokens & anchor_tokens)
            if same_project and within_window and (same_entity or overlap >= 1 or len(cluster) < 3):
                cluster.append(ev)
                placed = True
                break
        if not placed:
            clusters.append([ev])

    created_groups: list[ActivityGroup] = []
    for cluster in clusters:
        primary = next(
            (e for e in cluster if e.event_type in ("release_published", "pull_request_merged", "project_launched", "milestone_completed")),
            cluster[0],
        )
        group = ActivityGroup(
            workspace_id=workspace_id,
            project_id=primary.project_id,
            title=primary.title[:260],
            summary=f"Grouped {len(cluster)} related development events around '{primary.title[:120]}'.",
            grouping_reason="project + temporal proximity + shared entity/topic similarity",
        )
        db.add(group)
        db.flush()
        for ev in cluster:
            ev.group_id = group.id
            ev.processing_status = "grouped"
        created_groups.append(group)

    db.commit()
    return created_groups
