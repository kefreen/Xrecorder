"""Celery tasks for async processing."""

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import TaskLogger
from app.models.transcription import Transcription, TranscriptionStatus
from app.models.integration import Integration, IntegrationStatus
from app.services.transcription import transcription_service
from app.services.diarization import diarization_service
from app.services.sentiment import sentiment_service
from app.services.entities import entity_service
from app.services.llm import get_llm_provider
from app.workers.celery_app import celery_app


def get_sync_db_session():
    """Get a synchronous database session for Celery tasks."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocal()


@celery_app.task(bind=True, max_retries=3)
def process_transcription(self, transcription_id: str) -> dict[str, Any]:
    """Process a transcription job.

    This task handles:
    1. Audio file transcription via Google Speech-to-Text
    2. Speaker diarization
    3. Saving results to database

    Args:
        transcription_id: UUID of the transcription record.

    Returns:
        Processing result summary.
    """
    task_logger = TaskLogger("process_transcription")
    task_logger.log_start(self.request.id, transcription_id=transcription_id)
    start_time = time.time()

    db = get_sync_db_session()

    try:
        # Get transcription record
        transcription = db.query(Transcription).filter(
            Transcription.id == transcription_id
        ).first()

        if not transcription:
            raise ValueError(f"Transcription not found: {transcription_id}")

        # Update status
        transcription.status = TranscriptionStatus.TRANSCRIBING
        db.commit()

        # Run transcription
        import asyncio
        result = asyncio.run(
            transcription_service.transcribe_file(
                file_path=transcription.file_path,
                language_code=transcription.language.value.replace("_", "-"),
                enable_diarization=True,
            )
        )

        # Update transcription with results
        transcription.transcript_text = result.get("transcript_text")
        transcription.transcript_json = result.get("transcript_json")
        transcription.diarization_json = result.get("diarization_json")
        transcription.speaker_count = result.get("speaker_count")
        transcription.audio_duration_seconds = result.get("duration_seconds")
        transcription.status = TranscriptionStatus.ANALYZING
        db.commit()

        # Trigger analysis task
        analyze_transcript.delay(transcription_id)

        duration_ms = (time.time() - start_time) * 1000
        task_logger.log_success(
            self.request.id,
            duration_ms,
            transcription_id=transcription_id,
            duration_seconds=result.get("duration_seconds"),
        )

        return {
            "status": "success",
            "transcription_id": transcription_id,
            "duration_seconds": result.get("duration_seconds"),
            "speaker_count": result.get("speaker_count"),
        }

    except Exception as e:
        task_logger.log_failure(self.request.id, str(e), transcription_id=transcription_id)

        # Update transcription status
        if db:
            transcription = db.query(Transcription).filter(
                Transcription.id == transcription_id
            ).first()
            if transcription:
                transcription.mark_failed(str(e))
                db.commit()

        # Retry if possible
        if self.request.retries < self.max_retries:
            task_logger.log_retry(
                self.request.id,
                self.request.retries + 1,
                str(e),
            )
            raise self.retry(exc=e, countdown=60 * (self.request.retries + 1))

        raise

    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3)
def analyze_transcript(self, transcription_id: str) -> dict[str, Any]:
    """Analyze a transcription with LLM.

    This task handles:
    1. Sentiment analysis
    2. Entity extraction
    3. Summary generation
    4. Word frequency analysis

    Args:
        transcription_id: UUID of the transcription record.

    Returns:
        Analysis result summary.
    """
    task_logger = TaskLogger("analyze_transcript")
    task_logger.log_start(self.request.id, transcription_id=transcription_id)
    start_time = time.time()

    db = get_sync_db_session()

    try:
        # Get transcription record
        transcription = db.query(Transcription).filter(
            Transcription.id == transcription_id
        ).first()

        if not transcription:
            raise ValueError(f"Transcription not found: {transcription_id}")

        if not transcription.transcript_text:
            raise ValueError("No transcript text available for analysis")

        language = transcription.language.value.replace("_", "-")
        provider = get_llm_provider()
        transcription.llm_provider = provider.name

        import asyncio

        # Run sentiment analysis
        if transcription.transcript_json:
            sentiment_result = asyncio.run(
                sentiment_service.analyze_transcript_sentiment(
                    transcription.transcript_json,
                    language=language,
                )
            )
            transcription.sentiment_json = sentiment_result

        # Extract entities
        entities_result = asyncio.run(
            entity_service.extract_from_transcript(
                transcription.transcript_json or {"segments": [{"text": transcription.transcript_text}]},
                language=language,
            )
        )
        transcription.entities_json = entities_result.get("entities")

        # Generate summaries
        transcription.summary_executive = asyncio.run(
            provider.generate_summary(
                transcription.transcript_text,
                style="executive",
                language=language,
            )
        )

        transcription.summary_technical = asyncio.run(
            provider.generate_summary(
                transcription.transcript_text,
                style="technical",
                language=language,
            )
        )

        transcription.summary_commercial = asyncio.run(
            provider.generate_summary(
                transcription.transcript_text,
                style="commercial",
                language=language,
            )
        )

        # Generate word frequency
        transcription.word_frequency_json = asyncio.run(
            provider.generate_word_frequency(
                transcription.transcript_text,
                language=language,
            )
        )

        # Calculate engagement metrics
        if transcription.diarization_json:
            transcription.engagement_metrics_json = diarization_service.calculate_engagement_metrics(
                transcription.diarization_json,
                transcription.sentiment_json,
            )

        # Mark as completed
        transcription.mark_completed()
        db.commit()

        duration_ms = (time.time() - start_time) * 1000
        task_logger.log_success(
            self.request.id,
            duration_ms,
            transcription_id=transcription_id,
            llm_provider=provider.name,
        )

        return {
            "status": "success",
            "transcription_id": transcription_id,
            "llm_provider": provider.name,
        }

    except Exception as e:
        task_logger.log_failure(self.request.id, str(e), transcription_id=transcription_id)

        if db:
            transcription = db.query(Transcription).filter(
                Transcription.id == transcription_id
            ).first()
            if transcription:
                transcription.mark_failed(str(e))
                db.commit()

        if self.request.retries < self.max_retries:
            task_logger.log_retry(
                self.request.id,
                self.request.retries + 1,
                str(e),
            )
            raise self.retry(exc=e, countdown=60 * (self.request.retries + 1))

        raise

    finally:
        db.close()


@celery_app.task(bind=True)
def regenerate_summary(
    self,
    transcription_id: str,
    summary_type: str,
    llm_provider: str | None = None,
) -> dict[str, Any]:
    """Regenerate a specific summary type.

    Args:
        transcription_id: UUID of the transcription.
        summary_type: Type of summary (executive, technical, commercial).
        llm_provider: Optional LLM provider override.

    Returns:
        New summary content.
    """
    task_logger = TaskLogger("regenerate_summary")
    task_logger.log_start(
        self.request.id,
        transcription_id=transcription_id,
        summary_type=summary_type,
    )

    db = get_sync_db_session()

    try:
        transcription = db.query(Transcription).filter(
            Transcription.id == transcription_id
        ).first()

        if not transcription or not transcription.transcript_text:
            raise ValueError("Transcription not found or has no text")

        provider = get_llm_provider(llm_provider)
        language = transcription.language.value.replace("_", "-")

        import asyncio
        new_summary = asyncio.run(
            provider.generate_summary(
                transcription.transcript_text,
                style=summary_type,
                language=language,
            )
        )

        # Update appropriate summary field
        if summary_type == "executive":
            transcription.summary_executive = new_summary
        elif summary_type == "technical":
            transcription.summary_technical = new_summary
        elif summary_type == "commercial":
            transcription.summary_commercial = new_summary

        db.commit()

        return {
            "status": "success",
            "summary_type": summary_type,
            "llm_provider": provider.name,
            "summary": new_summary,
        }

    except Exception as e:
        task_logger.log_failure(self.request.id, str(e))
        raise

    finally:
        db.close()


@celery_app.task
def sync_integration(integration_id: str) -> dict[str, Any]:
    """Sync an integration (Google Drive, Salesforce).

    Args:
        integration_id: UUID of the integration.

    Returns:
        Sync result.
    """
    task_logger = TaskLogger("sync_integration")
    task_logger.log_start(integration_id, integration_id=integration_id)

    db = get_sync_db_session()

    try:
        integration = db.query(Integration).filter(
            Integration.id == integration_id
        ).first()

        if not integration:
            raise ValueError(f"Integration not found: {integration_id}")

        # Import appropriate service based on type
        if integration.type.value == "google_drive":
            from app.services.google_drive import google_drive_service
            result = google_drive_service.sync(integration)
        elif integration.type.value == "salesforce":
            from app.services.salesforce import salesforce_service
            result = salesforce_service.sync(integration)
        else:
            raise ValueError(f"Unknown integration type: {integration.type}")

        integration.update_sync(success=True)
        db.commit()

        return {"status": "success", "result": result}

    except Exception as e:
        task_logger.log_failure(integration_id, str(e))

        if db:
            integration = db.query(Integration).filter(
                Integration.id == integration_id
            ).first()
            if integration:
                integration.mark_error(str(e))
                integration.update_sync(success=False)
                db.commit()

        raise

    finally:
        db.close()


@celery_app.task
def sync_all_integrations() -> dict[str, Any]:
    """Sync all active integrations."""
    task_logger = TaskLogger("sync_all_integrations")
    task_logger.log_start("periodic")

    db = get_sync_db_session()

    try:
        integrations = db.query(Integration).filter(
            Integration.status == IntegrationStatus.ACTIVE
        ).all()

        results = {"synced": 0, "failed": 0}

        for integration in integrations:
            try:
                sync_integration.delay(str(integration.id))
                results["synced"] += 1
            except Exception:
                results["failed"] += 1

        return results

    finally:
        db.close()


@celery_app.task
def cleanup_old_uploads() -> dict[str, Any]:
    """Clean up old upload files."""
    task_logger = TaskLogger("cleanup_old_uploads")
    task_logger.log_start("periodic")

    db = get_sync_db_session()
    deleted_count = 0

    try:
        # Find completed transcriptions older than 7 days
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=7)

        old_transcriptions = db.query(Transcription).filter(
            Transcription.status == TranscriptionStatus.COMPLETED,
            Transcription.processed_at < cutoff_date,
            Transcription.file_path.isnot(None),
        ).all()

        for transcription in old_transcriptions:
            if transcription.file_path and os.path.exists(transcription.file_path):
                try:
                    os.remove(transcription.file_path)
                    transcription.file_path = None
                    deleted_count += 1
                except OSError:
                    pass

        db.commit()

        return {"deleted_files": deleted_count}

    finally:
        db.close()


@celery_app.task
def retry_failed_transcription(transcription_id: str) -> dict[str, Any]:
    """Retry a failed transcription.

    Args:
        transcription_id: UUID of the transcription.

    Returns:
        Retry status.
    """
    db = get_sync_db_session()

    try:
        transcription = db.query(Transcription).filter(
            Transcription.id == transcription_id
        ).first()

        if not transcription:
            raise ValueError(f"Transcription not found: {transcription_id}")

        if not transcription.can_retry:
            raise ValueError("Transcription cannot be retried (max retries exceeded)")

        # Reset status
        transcription.status = TranscriptionStatus.PENDING
        transcription.error_message = None
        db.commit()

        # Trigger reprocessing
        process_transcription.delay(transcription_id)

        return {"status": "queued", "retry_count": transcription.retry_count}

    finally:
        db.close()
