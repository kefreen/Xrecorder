"""Tests for Google Drive service."""

import pytest
from unittest.mock import MagicMock, patch

from app.services.google_drive import GoogleDriveService


class TestGoogleDriveService:
    def test_supported_mime_types(self):
        service = GoogleDriveService()
        assert "audio/mpeg" in service.SUPPORTED_MIME_TYPES
        assert "video/mp4" in service.SUPPORTED_MIME_TYPES
        assert "audio/wav" in service.SUPPORTED_MIME_TYPES

    def test_scopes(self):
        service = GoogleDriveService()
        assert len(service.SCOPES) == 2

    def test_get_service_no_token_raises(self):
        service = GoogleDriveService()
        integration = MagicMock()
        integration.access_token = None
        with pytest.raises(ValueError, match="No access token"):
            service._get_service(integration)

    def test_sync_no_folders(self):
        service = GoogleDriveService()
        integration = MagicMock()
        integration.config_json = {"watch_folders": []}
        integration.last_sync_at = None
        result = service.sync(integration)
        assert result["status"] == "no_folders_configured"
