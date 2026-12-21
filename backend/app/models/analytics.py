from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class AnalyticsImport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analytics_imports"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    filename: Mapped[str] = mapped_column(String(260), nullable=False)
    source: Mapped[str] = mapped_column(String(64), default="manual_csv", nullable=False)
    rows_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_skipped_duplicate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)  # completed, undone
    column_mapping: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class AnalyticsRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analytics_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "dedup_key", name="uq_analytics_records_ws_dedup"),
        Index("ix_analytics_records_ws_date", "workspace_id", "metric_date"),
    )

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    published_post_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("published_posts.id", ondelete="SET NULL"), nullable=True
    )
    import_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("analytics_imports.id", ondelete="CASCADE"), nullable=True, index=True
    )
    platform: Mapped[str] = mapped_column(String(48), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), default="post", nullable=False)
    post_title: Mapped[str] = mapped_column(String(320), nullable=False)
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    metric_source: Mapped[str] = mapped_column(
        String(32), default="manual_csv", nullable=False
    )  # provider_verified, manual_csv, user_entered
    dedup_key: Mapped[str] = mapped_column(String(128), nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reach: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reposts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    follower_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    profile_visits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    link_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    engagement_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)


class AnalyticsSnapshot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analytics_snapshots"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class AnalyticsInsight(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "analytics_insights"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    time_range: Mapped[str] = mapped_column(String(80), default="all_time", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
