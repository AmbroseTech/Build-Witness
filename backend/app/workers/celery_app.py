from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "buildwitness",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_default_queue="general",
    task_routes={
        "app.workers.tasks.sync_integration_task": {"queue": "integrations"},
        "app.workers.tasks.discover_stories_task": {"queue": "ai"},
        "app.workers.tasks.process_due_scheduled_posts": {"queue": "publishing"},
        "app.workers.tasks.generate_weekly_digest_task": {"queue": "general"},
    },
    beat_schedule={
        "process-due-scheduled-posts-every-minute": {
            "task": "app.workers.tasks.process_due_scheduled_posts",
            "schedule": 60.0,
        },
        "weekly-summary-reminder": {
            "task": "app.workers.tasks.generate_weekly_digest_task",
            "schedule": crontab(hour=9, minute=0, day_of_week=1),
        },
    },
)
