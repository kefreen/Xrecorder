"""Tests for database models."""

import pytest
from datetime import datetime, timezone

from app.models.user import User, UserRole
from app.models.transcription import Transcription, TranscriptionStatus, TranscriptionLanguage
from app.models.integration import Integration, IntegrationType, IntegrationStatus


class TestUserModel:
    """Tests for User model."""

    def test_user_creation(self):
        """Test creating a user instance."""
        user = User(
            email="test@example.com",
            name="Test User",
            google_id="google123",
            role=UserRole.USER,
        )

        assert user.email == "test@example.com"
        assert user.name == "Test User"
        assert user.role == UserRole.USER

    def test_user_admin_role(self):
        """Test user with admin role."""
        user = User(
            email="admin@example.com",
            name="Admin User",
            google_id="google_admin",
            role=UserRole.ADMIN,
        )

        assert user.role == UserRole.ADMIN


class TestTranscriptionModel:
    """Tests for Transcription model."""

    def test_transcription_creation(self):
        """Test creating a transcription instance."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            language=TranscriptionLanguage.PT_BR,
            status=TranscriptionStatus.PENDING,
        )

        assert transcription.filename == "test.mp3"
        assert transcription.status == TranscriptionStatus.PENDING
        assert transcription.language == TranscriptionLanguage.PT_BR

    def test_is_completed(self):
        """Test is_completed property."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.COMPLETED,
        )

        assert transcription.is_completed is True

        transcription.status = TranscriptionStatus.PENDING
        assert transcription.is_completed is False

    def test_is_failed(self):
        """Test is_failed property."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.FAILED,
        )

        assert transcription.is_failed is True

    def test_can_retry(self):
        """Test can_retry property."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.FAILED,
            retry_count=0,
        )

        assert transcription.can_retry is True

        transcription.retry_count = 3
        assert transcription.can_retry is False

        transcription.status = TranscriptionStatus.COMPLETED
        assert transcription.can_retry is False

    def test_mark_processing(self):
        """Test mark_processing method."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.PENDING,
        )

        transcription.mark_processing()
        assert transcription.status == TranscriptionStatus.PROCESSING

    def test_mark_completed(self):
        """Test mark_completed method."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.PROCESSING,
        )

        transcription.mark_completed()
        assert transcription.status == TranscriptionStatus.COMPLETED
        assert transcription.processed_at is not None

    def test_mark_failed(self):
        """Test mark_failed method."""
        transcription = Transcription(
            filename="test.mp3",
            original_filename="test.mp3",
            status=TranscriptionStatus.PROCESSING,
            retry_count=0,
        )

        transcription.mark_failed("Test error")
        assert transcription.status == TranscriptionStatus.FAILED
        assert transcription.error_message == "Test error"
        assert transcription.retry_count == 1


class TestIntegrationModel:
    """Tests for Integration model."""

    def test_integration_creation(self):
        """Test creating an integration instance."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="My Drive",
            status=IntegrationStatus.PENDING,
        )

        assert integration.type == IntegrationType.GOOGLE_DRIVE
        assert integration.status == IntegrationStatus.PENDING

    def test_is_active(self):
        """Test is_active property."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
        )

        assert integration.is_active is True

        integration.status = IntegrationStatus.ERROR
        assert integration.is_active is False

    def test_needs_reauth(self):
        """Test needs_reauth property."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            token_expires_at=None,
        )

        # No expiry set
        assert integration.needs_reauth is True

        # Set future expiry
        from datetime import timedelta
        integration.token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        assert integration.needs_reauth is False

        # Set past expiry
        integration.token_expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        assert integration.needs_reauth is True

    def test_mark_active(self):
        """Test mark_active method."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ERROR,
            last_error="Previous error",
        )

        integration.mark_active()
        assert integration.status == IntegrationStatus.ACTIVE
        assert integration.last_error is None

    def test_mark_error(self):
        """Test mark_error method."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
        )

        integration.mark_error("Connection failed")
        assert integration.status == IntegrationStatus.ERROR
        assert integration.last_error == "Connection failed"
