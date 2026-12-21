from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, JSONBCompat, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


class VoiceProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "voice_profiles"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), default="Primary Voice", nullable=False)
    style_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_tone: Mapped[str] = mapped_column(String(64), default="authentic_technical", nullable=False)
    sentence_length: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)  # short, medium, long
    humor_level: Mapped[str] = mapped_column(String(32), default="subtle", nullable=False)  # none, subtle, playful
    technical_depth: Mapped[str] = mapped_column(String(32), default="balanced", nullable=False)  # accessible, balanced, deep
    formality: Mapped[str] = mapped_column(String(32), default="conversational", nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="en", nullable=False)
    preferred_phrases: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    avoided_words: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    inferred_analysis: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WritingSample(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "writing_samples"

    voice_profile_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    platform: Mapped[str] = mapped_column(String(48), default="x_post", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)


class ContentIdea(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_ideas"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(280), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)


class ContentDraft(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "content_drafts"
    __table_args__ = (Index("ix_content_drafts_ws_status", "workspace_id", "status"),)

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    story_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("stories.id", ondelete="SET NULL"), nullable=True)
    journal_entry_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("journal_entries.id", ondelete="SET NULL"), nullable=True
    )
    voice_profile_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True
    )
    author_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    thread_posts: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    platform: Mapped[str] = mapped_column(String(48), default="x_post", nullable=False)
    mode: Mapped[str] = mapped_column(String(64), default="technical_storytelling", nullable=False)
    tone: Mapped[str] = mapped_column(String(64), default="authentic_technical", nullable=False)
    content_length: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False
    )  # draft, awaiting_approval, approved, scheduled, published, archived
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    evidence_refs: Mapped[list[dict[str, Any]]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    quality_report: Mapped[dict[str, Any]] = mapped_column(JSONBCompat(), default=dict, nullable=False)


class ContentVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_versions"

    draft_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("content_drafts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    thread_posts: Mapped[list[str]] = mapped_column(JSONBCompat(), default=list, nullable=False)
    change_note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_by: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class ContentTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_templates"

    workspace_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    platform: Mapped[str] = mapped_column(String(48), nullable=False)
    mode: Mapped[str] = mapped_column(String(64), nullable=False)
    template_body: Mapped[str] = mapped_column(Text, nullable=False)


class ContentAsset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_assets"

    draft_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("content_drafts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(260), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class AIGenerationJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_generation_jobs"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class AIUsageRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_usage_records"

    workspace_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(48), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
