from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Story(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "stories"
    __table_args__ = (Index("ix_stories_ws_status", "workspace_id", "status"),)

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    user_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    confirmed_facts: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    ai_interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    potential_audience: Mapped[str | None] = mapped_column(String(200), nullable=True)
    narrative_angle: Mapped[str | None] = mapped_column(String(240), nullable=True)
    recommended_platform: Mapped[str] = mapped_column(String(48), default="x_post", nullable=False)
    recommended_formats: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    score_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="candidate", nullable=False
    )  # candidate, approved, rejected, archived
    is_private: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StoryEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "story_events"
    __table_args__ = (UniqueConstraint("story_id", "activity_id", name="uq_story_events_story_activity"),)

    story_id: Mapped[str] = mapped_column(GUID(), ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("activity_events.id", ondelete="CASCADE"), nullable=False, index=True
    )


class StoryScore(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "story_scores"

    story_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("stories.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    significance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    user_impact: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    technical_complexity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    novelty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    learning_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    relatability: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    visual_potential: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    goal_relevance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence_quality: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)


class StoryEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "story_evidence"

    story_id: Mapped[str] = mapped_column(GUID(), ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_kind: Mapped[str] = mapped_column(String(48), default="confirmed_fact", nullable=False)  # confirmed_fact, user_context, link
    label: Mapped[str] = mapped_column(String(240), nullable=False)
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)


class StoryReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "story_reviews"

    story_id: Mapped[str] = mapped_column(GUID(), ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # approved, rejected, edited
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)
