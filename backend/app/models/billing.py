from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class SubscriptionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)  # free, pro, creator, team
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(320), nullable=False)
    monthly_price_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_projects: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_members: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    monthly_ai_generations: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    features: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscriptions"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    plan_id: Mapped[str] = mapped_column(GUID(), ForeignKey("subscription_plans.id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(48), default="none", nullable=False)
    external_subscription_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active, trialing, past_due, cancelled
    is_paid_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Invoice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "invoices"

    subscription_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_invoice_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    amount_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), default="usd", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="paid", nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UsageRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "usage_records"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # ai_generation, project_created, sync
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    period_key: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # YYYY-MM
