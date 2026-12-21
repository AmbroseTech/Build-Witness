from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class Integration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integrations"
    __table_args__ = (Index("ix_integrations_ws_provider", "workspace_id", "provider"),)

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(48), nullable=False)  # github, gitlab, bitbucket, linear, jira, notion, slack, discord
    account_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    external_account_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="disconnected", nullable=False
    )  # connected, syncing, needs_attention, disconnected, auth_expired
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rate_limit_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rate_limit_reset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class IntegrationCredential(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integration_credentials"

    integration_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("integrations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    access_token_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(32), default="bearer", nullable=False)
    scopes: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IntegrationRepository(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integration_repositories"
    __table_args__ = (
        UniqueConstraint("integration_id", "external_repo_id", name="uq_integration_repos_int_ext"),
    )

    integration_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_repo_id: Mapped[str] = mapped_column(String(200), nullable=False)
    full_name: Mapped[str] = mapped_column(String(300), nullable=False)
    html_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(120), default="main", nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_ai_processing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)


class IntegrationSync(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integration_syncs"

    integration_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="running", nullable=False)  # running, completed, failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    records_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_deduplicated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class IntegrationWebhook(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integration_webhooks"
    __table_args__ = (
        UniqueConstraint("provider", "delivery_id", name="uq_integration_webhooks_provider_delivery"),
    )

    integration_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("integrations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    delivery_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_name: Mapped[str] = mapped_column(String(120), nullable=False)
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(128), nullable=False)


class IntegrationError(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "integration_errors"

    integration_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    error_code: Mapped[str] = mapped_column(String(80), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
