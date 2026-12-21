from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select

from app.core.security import decrypt_secret
from app.database.base import utcnow
from app.database.session import SessionLocal
from app.integrations.adapters import get_adapter
from app.models.integrations import Integration, IntegrationCredential, IntegrationRepository, IntegrationSync
from app.models.publishing import ScheduledPost
from app.services.activity_service import ingest_normalized_events
from app.services.publishing_service import execute_scheduled_publish
from app.services.story_service import discover_stories
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def sync_integration_task(self, integration_id: str) -> dict[str, int]:
    db = SessionLocal()
    try:
        integ = db.get(Integration, integration_id)
        if not integ or integ.status == "disconnected":
            return {"imported": 0, "deduplicated": 0}
        cred = db.scalar(select(IntegrationCredential).where(IntegrationCredential.integration_id == integ.id))
        if not cred:
            return {"imported": 0, "deduplicated": 0}

        sync_row = IntegrationSync(integration_id=integ.id, status="running", started_at=utcnow())
        integ.status = "syncing"
        db.add(sync_row)
        db.commit()

        adapter = get_adapter(integ.provider)
        token = decrypt_secret(cred.access_token_encrypted)
        repos = db.scalars(
            select(IntegrationRepository).where(
                IntegrationRepository.integration_id == integ.id,
                IntegrationRepository.selected.is_(True),
            )
        ).all()

        total_imported = 0
        total_dedup = 0
        for repo in repos:
            raw_events = adapter.fetch_events(token, repo.full_name, since=integ.last_synced_at)
            created, dedup = ingest_normalized_events(
                db,
                workspace_id=integ.workspace_id,
                project_id=repo.project_id,
                source_integration=integ.provider,
                events=raw_events,
                visibility="private" if repo.is_private else "public",
            )
            total_imported += len(created)
            total_dedup += dedup

        now = utcnow()
        integ.status = "connected"
        integ.last_synced_at = now
        integ.next_sync_at = now + timedelta(minutes=30)
        sync_row.status = "completed"
        sync_row.completed_at = now
        sync_row.records_imported = total_imported
        sync_row.records_deduplicated = total_dedup
        db.commit()
        return {"imported": total_imported, "deduplicated": total_dedup}
    except Exception as exc:
        logger.exception("Integration sync failed for %s", integration_id)
        raise self.retry(exc=exc, countdown=2 ** self.request.retries * 15)
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=2)
def discover_stories_task(self, workspace_id: str, project_id: str | None = None) -> int:
    db = SessionLocal()
    try:
        stories = discover_stories(db, workspace_id=workspace_id, project_id=project_id)
        return len(stories)
    finally:
        db.close()


@celery_app.task
def process_due_scheduled_posts() -> int:
    db = SessionLocal()
    processed = 0
    try:
        now = utcnow()
        due = db.scalars(
            select(ScheduledPost).where(
                ScheduledPost.status == "scheduled",
                ScheduledPost.scheduled_for <= now,
            )
        ).all()
        for sched in due:
            execute_scheduled_publish(
                db,
                workspace_id=sched.workspace_id,
                scheduled_post_id=sched.id,
                confirmation_source="provider_confirmed",
            )
            processed += 1
        return processed
    finally:
        db.close()


@celery_app.task
def generate_weekly_digest_task() -> str:
    logger.info("Weekly digest scheduler tick completed")
    return "ok"
