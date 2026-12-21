from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class ActivityGroup(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "activity_groups"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(280), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    grouping_reason: Mapped[str | None] = mapped_column(String(240), nullable=True)


class ActivitySource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "activity_sources"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    source_name: Mapped[str] = mapped_column(String(240), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)


class ActivityEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "activity_events"
    __table_args__ = (
        UniqueConstraint("workspace_id", "source_integration", "dedup_hash", name="uq_activity_events_ws_src_dedup"),
        Index("ix_activity_events_ws_ts", "workspace_id", "event_timestamp"),
        Index("ix_activity_events_proj_ts", "project_id", "event_timestamp"),
    )

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    group_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("activity_groups.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("activity_sources.id", ondelete="SET NULL"), nullable=True
    )
    source_integration: Mapped[str] = mapped_column(String(48), default="manual", nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dedup_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor: Mapped[str | None] = mapped_column(String(200), nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    related_entity: Mapped[str | None] = mapped_column(String(200), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="private", nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), default="normalized", nullable=False)


class ActivityEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "activity_evidence"

    activity_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("activity_events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_type: Mapped[str] = mapped_column(String(48), nullable=False)  # commit_sha, pr_link, screenshot, note, metric
    label: Mapped[str] = mapped_column(String(240), nullable=False)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(default=True, nullable=False)
