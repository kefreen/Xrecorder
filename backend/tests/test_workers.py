"""Tests for Celery worker tasks."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch, AsyncMock

import pytest

from app.models.transcription import Transcription, TranscriptionStatus, TranscriptionLanguage
from app.models.integration import Integration, IntegrationStatus, IntegrationType


class TestProcessTranscription:
    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.transcription_service")
    @patch("app.workers.tasks.analyze_transcript")
    def test_success(self, mock_analyze, mock_ts, mock_db):
        import asyncio
        from app.workers.tasks import process_transcription

        # Setup mock DB
        mock_session = MagicMock()
        mock_db.return_value = mock_session

        # Setup mock transcription
        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.file_path = "/tmp/test.mp3"
        mock_transcription.language.value = "pt_BR"
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        # Setup mock transcription service
        mock_ts.transcribe_file = AsyncMock(return_value={
            "transcript_text": "Hello world",
            "transcript_json": {"words": []},
            "diarization_json": {"speakers": {}},
            "speaker_count": 2,
            "duration_seconds": 120,
        })

        # Use Celery's push_request to set up a fake request context for bound task
        process_transcription.push_request(id="test-task-id", retries=0)
        try:
            result = process_transcription.run(str(uuid.uuid4()))
        finally:
            process_transcription.pop_request()

        assert result["status"] == "success"
        assert result["speaker_count"] == 2
        mock_analyze.delay.assert_called_once()

    @patch("app.workers.tasks.get_sync_db_session")
    def test_transcription_not_found(self, mock_db):
        from app.workers.tasks import process_transcription

        mock_session = MagicMock()
        mock_db.return_value = mock_session
        mock_session.query.return_value.filter.return_value.first.return_value = None

        process_transcription.push_request(id="test-task-id", retries=0)
        try:
            with pytest.raises(ValueError, match="Transcription not found"):
                process_transcription.run(str(uuid.uuid4()))
        finally:
            process_transcription.pop_request()

    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.transcription_service")
    def test_retry_on_failure(self, mock_ts, mock_db):
        from app.workers.tasks import process_transcription

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.file_path = "/tmp/test.mp3"
        mock_transcription.language.value = "pt_BR"
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        mock_ts.transcribe_file = AsyncMock(side_effect=Exception("API Error"))

        mock_retry = MagicMock(side_effect=Exception("Retry"))
        process_transcription.push_request(id="test-task-id", retries=0)
        try:
            with patch.object(type(process_transcription._get_current_object()), 'retry', mock_retry):
                with pytest.raises(Exception):
                    process_transcription.run(str(uuid.uuid4()))
        finally:
            process_transcription.pop_request()

        mock_retry.assert_called_once()


class TestAnalyzeTranscript:
    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.get_llm_provider")
    @patch("app.workers.tasks.sentiment_service")
    @patch("app.workers.tasks.entity_service")
    @patch("app.workers.tasks.diarization_service")
    def test_success(self, mock_diar, mock_entity, mock_sentiment, mock_llm, mock_db):
        from app.workers.tasks import analyze_transcript

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.transcript_text = "Hello world"
        mock_transcription.transcript_json = {"segments": [{"text": "Hello world"}]}
        mock_transcription.diarization_json = {"speakers": {}}
        mock_transcription.language.value = "pt_BR"
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        mock_provider = MagicMock()
        mock_provider.name = "gemini"
        mock_provider.generate_summary = AsyncMock(return_value="Summary text")
        mock_provider.generate_word_frequency = AsyncMock(return_value={"hello": 1})
        mock_llm.return_value = mock_provider

        mock_sentiment.analyze_transcript_sentiment = AsyncMock(return_value={"segments": []})
        mock_entity.extract_from_transcript = AsyncMock(return_value={"entities": {}})
        mock_diar.calculate_engagement_metrics.return_value = {}

        analyze_transcript.push_request(id="test-task-id", retries=0)
        try:
            result = analyze_transcript.run(str(uuid.uuid4()))
        finally:
            analyze_transcript.pop_request()

        assert result["status"] == "success"
        assert result["llm_provider"] == "gemini"

    @patch("app.workers.tasks.get_sync_db_session")
    def test_no_transcript_text(self, mock_db):
        from app.workers.tasks import analyze_transcript

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.transcript_text = None
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        analyze_transcript.push_request(id="test-task-id", retries=0)
        try:
            with pytest.raises(ValueError, match="No transcript text"):
                analyze_transcript.run(str(uuid.uuid4()))
        finally:
            analyze_transcript.pop_request()


class TestRegenerateSummary:
    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.get_llm_provider")
    def test_regenerate_executive(self, mock_llm, mock_db):
        from app.workers.tasks import regenerate_summary

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.transcript_text = "Hello world"
        mock_transcription.language.value = "pt_BR"
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        mock_provider = MagicMock()
        mock_provider.name = "gemini"
        mock_provider.generate_summary = AsyncMock(return_value="New executive summary")
        mock_llm.return_value = mock_provider

        regenerate_summary.push_request(id="test-task-id")
        try:
            result = regenerate_summary.run(str(uuid.uuid4()), "executive")
        finally:
            regenerate_summary.pop_request()

        assert result["status"] == "success"
        assert result["summary_type"] == "executive"
        assert mock_transcription.summary_executive == "New executive summary"


class TestSyncIntegration:
    @patch("app.workers.tasks.get_sync_db_session")
    def test_google_drive_sync(self, mock_db):
        from app.workers.tasks import sync_integration

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_integration = MagicMock(spec=Integration)
        mock_integration.type.value = "google_drive"
        mock_session.query.return_value.filter.return_value.first.return_value = mock_integration

        with patch("app.services.google_drive.google_drive_service") as mock_drive:
            mock_drive.sync.return_value = {"status": "success", "new_files": 0}
            result = sync_integration(str(uuid.uuid4()))
            assert result["status"] == "success"

    @patch("app.workers.tasks.get_sync_db_session")
    def test_integration_not_found(self, mock_db):
        from app.workers.tasks import sync_integration

        mock_session = MagicMock()
        mock_db.return_value = mock_session
        mock_session.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(ValueError, match="Integration not found"):
            sync_integration(str(uuid.uuid4()))


class TestSyncAllIntegrations:
    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.sync_integration")
    def test_syncs_active_integrations(self, mock_sync, mock_db):
        from app.workers.tasks import sync_all_integrations

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_integration = MagicMock()
        mock_integration.id = uuid.uuid4()
        mock_session.query.return_value.filter.return_value.all.return_value = [mock_integration]

        mock_sync.delay = MagicMock()
        result = sync_all_integrations()
        assert result["synced"] == 1
        assert result["failed"] == 0


class TestRetryFailedTranscription:
    @patch("app.workers.tasks.get_sync_db_session")
    @patch("app.workers.tasks.process_transcription")
    def test_retry_success(self, mock_process, mock_db):
        from app.workers.tasks import retry_failed_transcription

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.can_retry = True
        mock_transcription.retry_count = 1
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        mock_process.delay = MagicMock()
        result = retry_failed_transcription(str(uuid.uuid4()))
        assert result["status"] == "queued"

    @patch("app.workers.tasks.get_sync_db_session")
    def test_retry_max_exceeded(self, mock_db):
        from app.workers.tasks import retry_failed_transcription

        mock_session = MagicMock()
        mock_db.return_value = mock_session

        mock_transcription = MagicMock(spec=Transcription)
        mock_transcription.can_retry = False
        mock_session.query.return_value.filter.return_value.first.return_value = mock_transcription

        with pytest.raises(ValueError, match="cannot be retried"):
            retry_failed_transcription(str(uuid.uuid4()))
