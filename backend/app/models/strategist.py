from __future__ import annotations

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, TimestampMixin, UUIDPrimaryKeyMixin


class AssistantConversation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "assistant_conversations"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(280), default="New Strategy Session", nullable=False)


class AssistantMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "assistant_messages"

    conversation_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("assistant_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # user, assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str | None] = mapped_column(String(48), nullable=True)


class AssistantSource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "assistant_sources"

    message_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("assistant_messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(48), nullable=False)  # project, activity, story, draft, analytics
    source_id: Mapped[str] = mapped_column(String(120), nullable=False)
    label: Mapped[str] = mapped_column(String(260), nullable=False)
