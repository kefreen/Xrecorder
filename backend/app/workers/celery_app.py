"""Celery application configuration."""

from celery import Celery

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "xrecorder",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.tasks"],
)

# Configure Celery
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,

    # Task execution settings
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,

    # Result backend settings
    result_expires=86400,  # 24 hours

    # Worker settings
    worker_prefetch_multiplier=1,  # One task at a time for heavy processing
    worker_concurrency=2,  # Number of concurrent workers

    # Task time limits
    task_soft_time_limit=3600,  # 1 hour soft limit
    task_time_limit=3900,  # 1 hour 5 minutes hard limit

    # Retry settings
    task_default_retry_delay=60,  # 1 minute
    task_max_retries=3,

    # Beat schedule (for periodic tasks)
    beat_schedule={
        "cleanup-old-uploads": {
            "task": "app.workers.tasks.cleanup_old_uploads",
            "schedule": 86400.0,  # Daily
        },
        "sync-integrations": {
            "task": "app.workers.tasks.sync_all_integrations",
            "schedule": 3600.0,  # Hourly
        },
    },
)

# Task routes
celery_app.conf.task_routes = {
    "app.workers.tasks.process_transcription": {"queue": "transcription"},
    "app.workers.tasks.analyze_transcript": {"queue": "analysis"},
    "app.workers.tasks.sync_integration": {"queue": "integration"},
    "app.workers.tasks.*": {"queue": "default"},
}
