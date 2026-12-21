from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class PublicProjectPage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "public_project_pages"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    headline: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    show_repository_link: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    show_tech_stack: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    show_milestones: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    seo_title: Mapped[str | None] = mapped_column(String(240), nullable=True)
    seo_description: Mapped[str | None] = mapped_column(String(320), nullable=True)
    social_metadata: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class PublicMilestone(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "public_milestones"
    __table_args__ = (UniqueConstraint("page_id", "milestone_id", name="uq_public_milestones_page_ms"),)

    page_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("public_project_pages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    milestone_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("project_milestones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PublicStory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "public_stories"
    __table_args__ = (UniqueConstraint("page_id", "story_id", name="uq_public_stories_page_story"),)

    page_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("public_project_pages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    story_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
