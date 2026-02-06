"""Tests for integration services (Google Drive and Salesforce)."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import asyncio

import pytest

from app.models.integration import Integration, IntegrationStatus, IntegrationType
from app.models.transcription import Transcription, TranscriptionLanguage, TranscriptionStatus
from app.services.google_drive import GoogleDriveService
from app.services.salesforce import SalesforceService


# ============ Fixtures ============

@pytest.fixture
def google_drive_service():
    """Create a GoogleDriveService instance for testing."""
    return GoogleDriveService()


@pytest.fixture
def salesforce_service():
    """Create a SalesforceService instance for testing."""
    return SalesforceService()


@pytest.fixture
def gdrive_integration():
    """Create a mock Google Drive integration."""
    integration = Integration(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        type=IntegrationType.GOOGLE_DRIVE,
        name="Google Drive",
        status=IntegrationStatus.ACTIVE,
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        config_json={"watch_folders": ["folder_a", "folder_b"]},
        sync_count={"success": 0, "failed": 0},
    )
    return integration


@pytest.fixture
def sf_integration():
    """Create a mock Salesforce integration."""
    integration = Integration(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        type=IntegrationType.SALESFORCE,
        name="Salesforce",
        status=IntegrationStatus.ACTIVE,
        access_token="sf_access_token",
        refresh_token="sf_refresh_token",
        config_json={
            "instance_url": "https://na1.salesforce.com",
            "object_type": "Task",
            "default_owner_id": "005xx000001",
        },
        sync_count={"success": 0, "failed": 0},
    )
    return integration


@pytest.fixture
def sf_integration_no_url():
    """Create a Salesforce integration without instance URL."""
    integration = Integration(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        type=IntegrationType.SALESFORCE,
        name="Salesforce",
        status=IntegrationStatus.ACTIVE,
        access_token="sf_access_token",
        config_json={"instance_url": "", "object_type": "Task"},
        sync_count={"success": 0, "failed": 0},
    )
    return integration


@pytest.fixture
def mock_transcription():
    """Create a mock transcription for Salesforce export tests."""
    transcription = Transcription(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        filename="meeting_recording.mp3",
        original_filename="meeting_recording.mp3",
        language=TranscriptionLanguage.PT_BR,
        status=TranscriptionStatus.COMPLETED,
        transcript_text="Reuniao sobre vendas e novos clientes.",
        summary_executive="Executive summary of the meeting.",
        summary_commercial="Commercial summary with action items.",
        entities_json={
            "names": ["Carlos", "Maria", "Pedro"],
            "dates": ["2024-01-15"],
            "values": ["R$50.000"],
        },
    )
    return transcription


# ============ Google Drive Service Tests ============

class TestGoogleDriveServiceGetService:
    """Tests for GoogleDriveService._get_service method."""

    def test_no_access_token_raises(self, google_drive_service):
        """Test that _get_service raises ValueError when no access token is set."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            access_token=None,
        )
        with pytest.raises(ValueError, match="No access token"):
            google_drive_service._get_service(integration)

    @patch("app.services.google_drive.build")
    @patch("app.services.google_drive.Credentials")
    def test_builds_service_with_credentials(
        self, mock_creds_class, mock_build, google_drive_service, gdrive_integration
    ):
        """Test that _get_service builds a Drive API service with correct credentials."""
        mock_creds_instance = MagicMock()
        mock_creds_class.return_value = mock_creds_instance

        google_drive_service._get_service(gdrive_integration)

        mock_creds_class.assert_called_once()
        call_kwargs = mock_creds_class.call_args
        assert call_kwargs[1]["token"] == "test_access_token"
        assert call_kwargs[1]["refresh_token"] == "test_refresh_token"
        mock_build.assert_called_once_with("drive", "v3", credentials=mock_creds_instance)


class TestGoogleDriveListFolderContents:
    """Tests for GoogleDriveService.list_folder_contents method."""

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_list_root_folder(self, mock_get_service, google_drive_service, gdrive_integration):
        """Test listing root folder contents."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {
            "files": [
                {
                    "id": "folder1",
                    "name": "Recordings",
                    "mimeType": "application/vnd.google-apps.folder",
                    "size": "0",
                },
                {
                    "id": "file1",
                    "name": "meeting.mp3",
                    "mimeType": "audio/mpeg",
                    "size": "1024000",
                    "createdTime": "2024-01-01T00:00:00Z",
                    "modifiedTime": "2024-01-01T00:00:00Z",
                },
            ],
        }
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        result = await google_drive_service.list_folder_contents(gdrive_integration)

        assert result["folder_id"] == "root"
        assert result["total_folders"] == 1
        assert result["total_files"] == 1
        assert result["folders"][0]["name"] == "Recordings"
        assert result["files"][0]["name"] == "meeting.mp3"

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_list_specific_folder(self, mock_get_service, google_drive_service, gdrive_integration):
        """Test listing a specific folder by ID."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {"files": []}
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        result = await google_drive_service.list_folder_contents(
            gdrive_integration, folder_id="specific_id"
        )

        assert result["folder_id"] == "specific_id"
        assert result["total_files"] == 0
        assert result["total_folders"] == 0

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_list_folder_filters_unsupported_types(
        self, mock_get_service, google_drive_service, gdrive_integration
    ):
        """Test that listing filters out unsupported file types."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {
            "files": [
                {"id": "f1", "name": "audio.mp3", "mimeType": "audio/mpeg", "size": "1000"},
                {"id": "f2", "name": "doc.pdf", "mimeType": "application/pdf", "size": "2000"},
                {"id": "f3", "name": "image.png", "mimeType": "image/png", "size": "3000"},
                {"id": "f4", "name": "video.mp4", "mimeType": "video/mp4", "size": "4000"},
            ],
        }
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        result = await google_drive_service.list_folder_contents(gdrive_integration)

        # Only audio/mpeg and video/mp4 should be in the files list
        assert result["total_files"] == 2
        file_names = [f["name"] for f in result["files"]]
        assert "audio.mp3" in file_names
        assert "video.mp4" in file_names
        assert "doc.pdf" not in file_names

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_list_folder_api_error(self, mock_get_service, google_drive_service, gdrive_integration):
        """Test that API errors are propagated from list_folder_contents."""
        mock_get_service.side_effect = Exception("API rate limit exceeded")

        with pytest.raises(Exception, match="API rate limit exceeded"):
            await google_drive_service.list_folder_contents(gdrive_integration)


class TestGoogleDriveDownloadFile:
    """Tests for GoogleDriveService.download_file method."""

    @pytest.mark.asyncio
    @patch("builtins.open", MagicMock())
    @patch("app.services.google_drive.MediaIoBaseDownload")
    @patch.object(GoogleDriveService, "_get_service")
    async def test_download_file_success(
        self, mock_get_service, mock_download_class, google_drive_service, gdrive_integration
    ):
        """Test successful file download from Google Drive."""
        mock_service = MagicMock()
        mock_files = MagicMock()

        # Mock get metadata
        mock_get_meta = MagicMock()
        mock_get_meta.execute.return_value = {
            "id": "file123",
            "name": "recording.mp3",
            "mimeType": "audio/mpeg",
            "size": "5000",
        }
        mock_files.get.return_value = mock_get_meta

        # Mock get_media
        mock_files.get_media.return_value = MagicMock()
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        # Mock download
        mock_downloader = MagicMock()
        mock_downloader.next_chunk.return_value = (None, True)
        mock_download_class.return_value = mock_downloader

        result = await google_drive_service.download_file(
            gdrive_integration, "file123", "/tmp/recording.mp3"
        )

        assert result["id"] == "file123"
        assert result["name"] == "recording.mp3"
        assert result["mime_type"] == "audio/mpeg"
        assert result["size"] == 5000
        assert result["destination_path"] == "/tmp/recording.mp3"


class TestGoogleDriveGetNewFilesSince:
    """Tests for GoogleDriveService.get_new_files_since method."""

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_get_new_files(self, mock_get_service, google_drive_service, gdrive_integration):
        """Test getting new files since a given datetime."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {
            "files": [
                {
                    "id": "new1",
                    "name": "new_recording.mp3",
                    "mimeType": "audio/mpeg",
                    "size": "2000",
                    "createdTime": "2024-01-10T00:00:00Z",
                    "modifiedTime": "2024-01-10T00:00:00Z",
                },
            ],
        }
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        since = datetime(2024, 1, 1, 0, 0, 0)
        result = await google_drive_service.get_new_files_since(
            gdrive_integration, "folder_a", since
        )

        assert len(result) == 1
        assert result[0]["name"] == "new_recording.mp3"

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_get_new_files_filters_unsupported(
        self, mock_get_service, google_drive_service, gdrive_integration
    ):
        """Test that get_new_files_since filters out unsupported file types."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {
            "files": [
                {"id": "a1", "name": "audio.wav", "mimeType": "audio/wav", "size": "1000"},
                {"id": "a2", "name": "doc.txt", "mimeType": "text/plain", "size": "500"},
            ],
        }
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        since = datetime(2024, 1, 1)
        result = await google_drive_service.get_new_files_since(
            gdrive_integration, "folder_a", since
        )

        assert len(result) == 1
        assert result[0]["name"] == "audio.wav"

    @pytest.mark.asyncio
    @patch.object(GoogleDriveService, "_get_service")
    async def test_get_new_files_empty(self, mock_get_service, google_drive_service, gdrive_integration):
        """Test getting new files when none exist returns empty list."""
        mock_service = MagicMock()
        mock_files = MagicMock()
        mock_list = MagicMock()
        mock_list.execute.return_value = {"files": []}
        mock_files.list.return_value = mock_list
        mock_service.files.return_value = mock_files
        mock_get_service.return_value = mock_service

        since = datetime(2024, 1, 1)
        result = await google_drive_service.get_new_files_since(
            gdrive_integration, "folder_a", since
        )

        assert result == []


class TestGoogleDriveSync:
    """Tests for GoogleDriveService.sync method."""

    @patch.object(GoogleDriveService, "get_new_files_since", new_callable=AsyncMock)
    def test_sync_no_folders_configured(self, mock_get_new, google_drive_service):
        """Test sync with no watch folders configured."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            access_token="token",
            config_json={"watch_folders": []},
            sync_count={"success": 0, "failed": 0},
        )

        result = google_drive_service.sync(integration)

        assert result["status"] == "no_folders_configured"
        assert result["new_files"] == 0
        mock_get_new.assert_not_called()

    @patch.object(GoogleDriveService, "get_new_files_since", new_callable=AsyncMock)
    def test_sync_with_folders(self, mock_get_new, google_drive_service, gdrive_integration):
        """Test sync with watch folders finds new files."""
        mock_get_new.return_value = [
            {"id": "f1", "name": "new_file.mp3"},
        ]
        gdrive_integration.last_sync_at = datetime.now(timezone.utc) - timedelta(hours=1)

        result = google_drive_service.sync(gdrive_integration)

        assert result["status"] == "success"
        assert result["new_files"] == 2  # 1 file per folder, 2 folders
        assert result["folders_synced"] == 2

    @patch.object(GoogleDriveService, "get_new_files_since", new_callable=AsyncMock)
    def test_sync_no_config(self, mock_get_new, google_drive_service):
        """Test sync with None config_json."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            access_token="token",
            config_json=None,
            sync_count={"success": 0, "failed": 0},
        )

        result = google_drive_service.sync(integration)

        assert result["status"] == "no_folders_configured"

    @patch.object(GoogleDriveService, "get_new_files_since", new_callable=AsyncMock)
    def test_sync_handles_folder_error(self, mock_get_new, google_drive_service, gdrive_integration):
        """Test sync continues when one folder raises an error."""
        mock_get_new.side_effect = [
            Exception("API error"),
            [{"id": "f1", "name": "file.mp3"}],
        ]
        gdrive_integration.last_sync_at = datetime.now(timezone.utc) - timedelta(hours=1)

        result = google_drive_service.sync(gdrive_integration)

        assert result["status"] == "success"
        assert result["new_files"] == 1
        assert result["folders_synced"] == 2


class TestGoogleDriveSupportedMimeTypes:
    """Tests for GoogleDriveService MIME type support constants."""

    def test_supported_mime_types(self, google_drive_service):
        """Test that the service defines expected supported MIME types."""
        assert "audio/mpeg" in google_drive_service.SUPPORTED_MIME_TYPES
        assert "audio/wav" in google_drive_service.SUPPORTED_MIME_TYPES
        assert "video/mp4" in google_drive_service.SUPPORTED_MIME_TYPES
        assert "audio/webm" in google_drive_service.SUPPORTED_MIME_TYPES

    def test_scopes(self, google_drive_service):
        """Test that the service defines expected OAuth scopes."""
        assert len(google_drive_service.SCOPES) >= 1
        assert any("drive" in scope for scope in google_drive_service.SCOPES)


# ============ Salesforce Service Tests ============

class TestSalesforceServiceGetClient:
    """Tests for SalesforceService._get_client method."""

    @patch("app.services.salesforce.Salesforce")
    def test_get_client_success(self, mock_sf_class, salesforce_service, sf_integration):
        """Test successful Salesforce client creation."""
        mock_sf_instance = MagicMock()
        mock_sf_class.return_value = mock_sf_instance

        client = salesforce_service._get_client(sf_integration)

        mock_sf_class.assert_called_once_with(
            instance_url="https://na1.salesforce.com",
            session_id="sf_access_token",
        )
        assert client == mock_sf_instance

    def test_get_client_no_access_token(self, salesforce_service):
        """Test _get_client raises ValueError when no access token is set."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
            access_token=None,
            config_json={"instance_url": "https://na1.salesforce.com"},
        )

        with pytest.raises(ValueError, match="No access token"):
            salesforce_service._get_client(integration)

    def test_get_client_no_instance_url(self, salesforce_service, sf_integration_no_url):
        """Test _get_client raises ValueError when instance URL is empty."""
        with pytest.raises(ValueError, match="No Salesforce instance URL"):
            salesforce_service._get_client(sf_integration_no_url)

    def test_get_client_no_config(self, salesforce_service):
        """Test _get_client raises ValueError when config_json is None."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
            access_token="token",
            config_json=None,
        )

        with pytest.raises(ValueError, match="No Salesforce instance URL"):
            salesforce_service._get_client(integration)


class TestSalesforceCreateTask:
    """Tests for SalesforceService.create_task method."""

    @pytest.mark.asyncio
    async def test_create_task_success(self, salesforce_service, sf_integration):
        """Test successful Salesforce Task creation."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000001",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_task(
                sf_integration,
                subject="Test Task",
                description="Task description",
            )

            assert result["success"] is True
            assert result["id"] == "00Txx000001"
            assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_create_task_with_related_to(self, salesforce_service, sf_integration):
        """Test creating a Task with a related record ID."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000002",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_task(
                sf_integration,
                subject="Related Task",
                description="Description",
                related_to_id="001xx000001",
            )

            assert result["success"] is True
            # Verify WhatId was included in the task data
            create_call = mock_sf.Task.create.call_args[0][0]
            assert create_call["WhatId"] == "001xx000001"

    @pytest.mark.asyncio
    async def test_create_task_includes_default_owner(
        self, salesforce_service, sf_integration
    ):
        """Test that default_owner_id from config is included in task data."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000003",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_task(
                sf_integration,
                subject="Owned Task",
                description="Description",
            )

            create_call = mock_sf.Task.create.call_args[0][0]
            assert create_call["OwnerId"] == "005xx000001"

    @pytest.mark.asyncio
    async def test_create_task_auth_failure(self, salesforce_service, sf_integration):
        """Test that SalesforceAuthenticationFailed is re-raised as ValueError."""
        from simple_salesforce import SalesforceAuthenticationFailed

        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.side_effect = SalesforceAuthenticationFailed(401, "Authentication failed")
            mock_sf_class.return_value = mock_sf

            with pytest.raises(ValueError, match="Salesforce authentication failed"):
                await salesforce_service.create_task(
                    sf_integration,
                    subject="Test",
                    description="Test",
                )


class TestSalesforceCreateNote:
    """Tests for SalesforceService.create_note method."""

    @pytest.mark.asyncio
    async def test_create_note_success(self, salesforce_service, sf_integration):
        """Test successful Salesforce Note creation."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.ContentNote.create.return_value = {
                "success": True,
                "id": "069xx000001",
                "errors": [],
            }
            mock_sf.ContentDocumentLink.create.return_value = {"success": True}
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_note(
                sf_integration,
                title="Test Note",
                body="Note content here.",
                parent_id="001xx000001",
            )

            assert result["success"] is True
            assert result["id"] == "069xx000001"
            # Verify ContentDocumentLink was created
            mock_sf.ContentDocumentLink.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_note_failure_no_link(self, salesforce_service, sf_integration):
        """Test that no document link is created when note creation fails."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.ContentNote.create.return_value = {
                "success": False,
                "id": None,
                "errors": ["Insufficient permissions"],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_note(
                sf_integration,
                title="Test Note",
                body="Note content.",
                parent_id="001xx000001",
            )

            assert result["success"] is False
            # ContentDocumentLink should not be created
            mock_sf.ContentDocumentLink.create.assert_not_called()


class TestSalesforceCreateTranscriptionRecord:
    """Tests for SalesforceService.create_transcription_record method."""

    @pytest.mark.asyncio
    async def test_create_task_from_transcription(
        self, salesforce_service, sf_integration, mock_transcription
    ):
        """Test creating a Salesforce Task from a transcription."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000010",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_transcription_record(
                sf_integration, mock_transcription
            )

            assert result["success"] is True
            create_call = mock_sf.Task.create.call_args[0][0]
            assert "meeting_recording.mp3" in create_call["Subject"]
            assert "Executive summary" in create_call["Description"]

    @pytest.mark.asyncio
    async def test_create_note_from_transcription(
        self, salesforce_service, mock_transcription
    ):
        """Test creating a Salesforce Note from a transcription when object_type is Note."""
        sf_note_integration = Integration(
            id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            type=IntegrationType.SALESFORCE,
            name="Salesforce",
            status=IntegrationStatus.ACTIVE,
            access_token="sf_token",
            config_json={
                "instance_url": "https://na1.salesforce.com",
                "object_type": "Note",
                "default_parent_id": "001xx000001",
            },
            sync_count={"success": 0, "failed": 0},
        )

        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.ContentNote.create.return_value = {
                "success": True,
                "id": "069xx000002",
                "errors": [],
            }
            mock_sf.ContentDocumentLink.create.return_value = {"success": True}
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_transcription_record(
                sf_note_integration, mock_transcription
            )

            assert result["success"] is True
            assert result["id"] == "069xx000002"

    @pytest.mark.asyncio
    async def test_transcription_record_includes_entities(
        self, salesforce_service, sf_integration, mock_transcription
    ):
        """Test that transcription record description includes extracted entities."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000020",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            await salesforce_service.create_transcription_record(
                sf_integration, mock_transcription
            )

            create_call = mock_sf.Task.create.call_args[0][0]
            description = create_call["Description"]
            assert "Carlos" in description
            assert "R$50.000" in description

    @pytest.mark.asyncio
    async def test_transcription_record_with_related_id(
        self, salesforce_service, sf_integration, mock_transcription
    ):
        """Test creating transcription record linked to a specific Salesforce record."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.Task.create.return_value = {
                "success": True,
                "id": "00Txx000030",
                "errors": [],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.create_transcription_record(
                sf_integration, mock_transcription, related_to_id="006xx000001"
            )

            assert result["success"] is True
            create_call = mock_sf.Task.create.call_args[0][0]
            assert create_call["WhatId"] == "006xx000001"


class TestSalesforceSearchRecords:
    """Tests for SalesforceService.search_records method."""

    @pytest.mark.asyncio
    async def test_search_returns_results(self, salesforce_service, sf_integration):
        """Test searching Salesforce records returns matching items."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.search.return_value = {
                "searchRecords": [
                    {"Id": "001xx1", "Name": "Acme Corp", "attributes": {"type": "Account"}},
                    {"Id": "003xx1", "Name": "John Acme", "attributes": {"type": "Contact"}},
                ],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.search_records(sf_integration, "acme")

            assert len(result) == 2
            assert result[0]["id"] == "001xx1"
            assert result[0]["name"] == "Acme Corp"
            assert result[0]["type"] == "Account"

    @pytest.mark.asyncio
    async def test_search_empty_results(self, salesforce_service, sf_integration):
        """Test searching Salesforce with no matching records."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.search.return_value = {"searchRecords": []}
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.search_records(sf_integration, "nonexistent_term")

            assert result == []

    @pytest.mark.asyncio
    async def test_search_default_object_types(self, salesforce_service, sf_integration):
        """Test that search uses default object types when none specified."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.search.return_value = {"searchRecords": []}
            mock_sf_class.return_value = mock_sf

            await salesforce_service.search_records(sf_integration, "test")

            search_query = mock_sf.search.call_args[0][0]
            assert "Account" in search_query
            assert "Contact" in search_query
            assert "Opportunity" in search_query
            assert "Lead" in search_query

    @pytest.mark.asyncio
    async def test_search_custom_object_types(self, salesforce_service, sf_integration):
        """Test that search uses custom object types when specified."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.search.return_value = {"searchRecords": []}
            mock_sf_class.return_value = mock_sf

            await salesforce_service.search_records(
                sf_integration, "test", object_types=["Account", "Case"]
            )

            search_query = mock_sf.search.call_args[0][0]
            assert "Account" in search_query
            assert "Case" in search_query
            assert "Contact" not in search_query

    @pytest.mark.asyncio
    async def test_search_api_error(self, salesforce_service, sf_integration):
        """Test that search raises when Salesforce API errors."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.search.side_effect = Exception("SOSL query error")
            mock_sf_class.return_value = mock_sf

            with pytest.raises(Exception, match="SOSL query error"):
                await salesforce_service.search_records(sf_integration, "test")


class TestSalesforceTestConnection:
    """Tests for SalesforceService.test_connection method."""

    @pytest.mark.asyncio
    async def test_connection_success(self, salesforce_service, sf_integration):
        """Test successful Salesforce connection test."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.query.return_value = {
                "records": [{"Id": "00Dxx001", "Name": "Test Organization"}],
            }
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.test_connection(sf_integration)

            assert result["success"] is True
            assert result["organization"]["Name"] == "Test Organization"

    @pytest.mark.asyncio
    async def test_connection_auth_failure(self, salesforce_service, sf_integration):
        """Test connection test with authentication failure."""
        from simple_salesforce import SalesforceAuthenticationFailed

        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.query.side_effect = SalesforceAuthenticationFailed(401, "Authentication failed")
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.test_connection(sf_integration)

            assert result["success"] is False
            assert result["error"] == "Authentication failed"

    @pytest.mark.asyncio
    async def test_connection_generic_error(self, salesforce_service, sf_integration):
        """Test connection test with a generic API error."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.query.side_effect = Exception("Network timeout")
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.test_connection(sf_integration)

            assert result["success"] is False
            assert "Network timeout" in result["error"]

    @pytest.mark.asyncio
    async def test_connection_empty_org_records(self, salesforce_service, sf_integration):
        """Test connection test when org query returns no records."""
        with patch("app.services.salesforce.Salesforce") as mock_sf_class:
            mock_sf = MagicMock()
            mock_sf.query.return_value = {"records": []}
            mock_sf_class.return_value = mock_sf

            result = await salesforce_service.test_connection(sf_integration)

            assert result["success"] is True
            assert result["organization"] is None


class TestSalesforceSync:
    """Tests for SalesforceService.sync method."""

    def test_sync_auto_sync_disabled(self, salesforce_service, sf_integration):
        """Test sync when auto_sync is disabled."""
        sf_integration.config_json["auto_sync"] = False

        result = salesforce_service.sync(sf_integration)

        assert result["status"] == "auto_sync_disabled"

    def test_sync_auto_sync_enabled(self, salesforce_service):
        """Test sync when auto_sync is enabled."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
            access_token="token",
            config_json={
                "instance_url": "https://na1.salesforce.com",
                "auto_sync": True,
            },
            sync_count={"success": 0, "failed": 0},
        )

        result = salesforce_service.sync(integration)

        assert result["status"] == "success"

    def test_sync_no_config(self, salesforce_service):
        """Test sync with no config_json defaults to auto_sync disabled."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
            access_token="token",
            config_json=None,
            sync_count={"success": 0, "failed": 0},
        )

        result = salesforce_service.sync(integration)

        assert result["status"] == "auto_sync_disabled"


# ============ Integration Model Tests ============

class TestIntegrationModelMethods:
    """Additional tests for Integration model helper methods."""

    def test_mark_active_clears_error(self):
        """Test that mark_active clears last_error."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ERROR,
            last_error="Token expired",
        )

        integration.mark_active()

        assert integration.status == IntegrationStatus.ACTIVE
        assert integration.last_error is None

    def test_mark_error_sets_fields(self):
        """Test that mark_error sets status and error message."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
        )

        integration.mark_error("Rate limit exceeded")

        assert integration.status == IntegrationStatus.ERROR
        assert integration.last_error == "Rate limit exceeded"

    def test_update_sync_success(self):
        """Test that update_sync increments success count."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            sync_count={"success": 2, "failed": 1},
        )

        integration.update_sync(success=True)

        assert integration.sync_count["success"] == 3
        assert integration.sync_count["failed"] == 1
        assert integration.last_sync_at is not None

    def test_update_sync_failure(self):
        """Test that update_sync increments failed count."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            sync_count={"success": 2, "failed": 1},
        )

        integration.update_sync(success=False)

        assert integration.sync_count["success"] == 2
        assert integration.sync_count["failed"] == 2
        assert integration.last_sync_at is not None

    def test_is_active_property(self):
        """Test is_active property returns correct values for each status."""
        integration = Integration(
            type=IntegrationType.SALESFORCE,
            name="SF",
            status=IntegrationStatus.ACTIVE,
        )
        assert integration.is_active is True

        integration.status = IntegrationStatus.INACTIVE
        assert integration.is_active is False

        integration.status = IntegrationStatus.ERROR
        assert integration.is_active is False

        integration.status = IntegrationStatus.PENDING
        assert integration.is_active is False

    def test_needs_reauth_no_expiry(self):
        """Test needs_reauth returns True when no token_expires_at is set."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            token_expires_at=None,
        )
        assert integration.needs_reauth is True

    def test_needs_reauth_future_expiry(self):
        """Test needs_reauth returns False when token expires in the future."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        assert integration.needs_reauth is False

    def test_needs_reauth_past_expiry(self):
        """Test needs_reauth returns True when token has expired."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
            token_expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        assert integration.needs_reauth is True

    def test_repr(self):
        """Test Integration __repr__ method."""
        integration = Integration(
            type=IntegrationType.GOOGLE_DRIVE,
            name="Drive",
            status=IntegrationStatus.ACTIVE,
        )
        repr_str = repr(integration).lower()
        assert "google_drive" in repr_str
        assert "active" in repr_str

    def test_integration_types_enum(self):
        """Test IntegrationType enum values."""
        assert IntegrationType.GOOGLE_DRIVE.value == "google_drive"
        assert IntegrationType.SALESFORCE.value == "salesforce"

    def test_integration_status_enum(self):
        """Test IntegrationStatus enum values."""
        assert IntegrationStatus.ACTIVE.value == "active"
        assert IntegrationStatus.INACTIVE.value == "inactive"
        assert IntegrationStatus.ERROR.value == "error"
        assert IntegrationStatus.PENDING.value == "pending"
