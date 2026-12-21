from __future__ import annotations

from datetime import date

from sqlalchemy import Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class JournalEntry(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "journal_entries"
    __table_args__ = (Index("ix_journal_entries_ws_date", "workspace_id", "entry_date"),)

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    author_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    story_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("stories.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    body_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    entry_type: Mapped[str] = mapped_column(
        String(48), default="daily_summary", nullable=False
    )  # daily_summary, weekly_summary, monthly_summary, milestone, lesson, challenge, decision, achievement, reflection
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    visibility: Mapped[str] = mapped_column(String(32), default="private", nullable=False)


class JournalAttachment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "journal_attachments"

    entry_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(260), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class JournalTag(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "journal_tags"
    __table_args__ = (UniqueConstraint("entry_id", "name", name="uq_journal_tags_entry_name"),)

    entry_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
