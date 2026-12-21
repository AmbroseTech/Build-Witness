from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class PublishingAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "publishing_accounts"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(48), nullable=False)  # x, linkedin, reddit, devto, manual
    account_label: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="manual_only", nullable=False)
    credentials_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class ScheduledPost(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "scheduled_posts"
    __table_args__ = (Index("ix_scheduled_posts_ws_for", "workspace_id", "scheduled_for"),)

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    draft_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("content_drafts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    publishing_account_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("publishing_accounts.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[str] = mapped_column(String(48), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="scheduled", nullable=False
    )  # awaiting_approval, scheduled, publishing, published, failed, cancelled
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    approved_by: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class PublishedPost(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "published_posts"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    draft_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("content_drafts.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_post_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("scheduled_posts.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    published_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    external_post_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    confirmation_source: Mapped[str] = mapped_column(
        String(32), default="user_confirmed", nullable=False
    )  # provider_confirmed, user_confirmed
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PublicationAttempt(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "publication_attempts"

    scheduled_post_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("scheduled_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # succeeded, failed
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_metadata: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class PublicationError(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "publication_errors"

    attempt_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("publication_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    error_code: Mapped[str] = mapped_column(String(80), nullable=False)
    error_detail: Mapped[str] = mapped_column(Text, nullable=False)
