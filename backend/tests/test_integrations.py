"""Tests for integration routes."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.integration import Integration, IntegrationStatus, IntegrationType
from app.models.user import User


@pytest_asyncio.fixture
async def test_integration(db_session: AsyncSession, test_user: User) -> Integration:
    """Create a test Google Drive integration."""
    integration = Integration(
        id=uuid.uuid4(),
        user_id=test_user.id,
        type=IntegrationType.GOOGLE_DRIVE,
        name="Google Drive",
        status=IntegrationStatus.ACTIVE,
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        config_json={"watch_folders": ["folder1"]},
    )
    db_session.add(integration)
    await db_session.commit()
    await db_session.refresh(integration)
    return integration


@pytest_asyncio.fixture
async def sf_integration(db_session: AsyncSession, test_user: User) -> Integration:
    """Create a test Salesforce integration."""
    integration = Integration(
        id=uuid.uuid4(),
        user_id=test_user.id,
        type=IntegrationType.SALESFORCE,
        name="Salesforce",
        status=IntegrationStatus.ACTIVE,
        access_token="sf_test_token",
        refresh_token="sf_refresh_token",
        config_json={"instance_url": "https://test.salesforce.com", "object_type": "Task"},
    )
    db_session.add(integration)
    await db_session.commit()
    await db_session.refresh(integration)
    return integration


class TestListIntegrations:
    """Tests for GET /api/integrations/ endpoint."""

    @pytest.mark.asyncio
    async def test_list_empty(self, client: AsyncClient, test_user):
        """Test listing integrations when user has none."""
        response = await client.get("/api/integrations/")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["items"] == []

    @pytest.mark.asyncio
    async def test_list_with_integrations(self, client: AsyncClient, test_integration):
        """Test listing integrations returns existing integration."""
        response = await client.get("/api/integrations/")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["type"] == "google_drive"

    @pytest.mark.asyncio
    async def test_list_with_multiple_integrations(
        self, client: AsyncClient, test_integration, sf_integration
    ):
        """Test listing integrations returns all user integrations."""
        response = await client.get("/api/integrations/")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        types = {item["type"] for item in data["items"]}
        assert types == {"google_drive", "salesforce"}

    @pytest.mark.asyncio
    async def test_list_contains_expected_fields(self, client: AsyncClient, test_integration):
        """Test that integration list items contain all expected fields."""
        response = await client.get("/api/integrations/")
        assert response.status_code == 200
        data = response.json()
        item = data["items"][0]
        assert "id" in item
        assert "user_id" in item
        assert "type" in item
        assert "name" in item
        assert "status" in item
        assert "config_json" in item
        assert "created_at" in item
        assert "updated_at" in item


class TestGetIntegration:
    """Tests for GET /api/integrations/{id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_existing(self, client: AsyncClient, test_integration):
        """Test getting an existing integration by ID."""
        response = await client.get(f"/api/integrations/{test_integration.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Google Drive"
        assert data["type"] == "google_drive"
        assert data["status"] == "active"

    @pytest.mark.asyncio
    async def test_get_nonexistent(self, client: AsyncClient, test_user):
        """Test getting a non-existent integration returns 404."""
        response = await client.get(f"/api/integrations/{uuid.uuid4()}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_returns_config(self, client: AsyncClient, test_integration):
        """Test that getting an integration includes config_json."""
        response = await client.get(f"/api/integrations/{test_integration.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["config_json"] == {"watch_folders": ["folder1"]}

    @pytest.mark.asyncio
    async def test_get_invalid_uuid(self, client: AsyncClient, test_user):
        """Test getting integration with invalid UUID returns 422."""
        response = await client.get("/api/integrations/invalid-uuid")
        assert response.status_code == 422


class TestDeleteIntegration:
    """Tests for DELETE /api/integrations/{id} endpoint."""

    @pytest.mark.asyncio
    async def test_delete_existing(self, client: AsyncClient, test_integration):
        """Test deleting an existing integration."""
        response = await client.delete(f"/api/integrations/{test_integration.id}")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        # Verify deleted
        response = await client.get(f"/api/integrations/{test_integration.id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_nonexistent(self, client: AsyncClient, test_user):
        """Test deleting a non-existent integration returns 404."""
        response = await client.delete(f"/api/integrations/{uuid.uuid4()}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_removes_from_list(self, client: AsyncClient, test_integration):
        """Test that deleted integration no longer appears in list."""
        # Confirm integration exists in list
        response = await client.get("/api/integrations/")
        assert response.json()["total"] == 1

        # Delete integration
        await client.delete(f"/api/integrations/{test_integration.id}")

        # Verify it's gone from list
        response = await client.get("/api/integrations/")
        assert response.json()["total"] == 0


class TestTriggerSync:
    """Tests for POST /api/integrations/{id}/sync endpoint."""

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.sync_integration")
    async def test_sync_active_integration(self, mock_sync, client: AsyncClient, test_integration):
        """Test triggering sync on an active integration."""
        mock_sync.delay = MagicMock()
        response = await client.post(f"/api/integrations/{test_integration.id}/sync")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["integration_id"] == str(test_integration.id)
        mock_sync.delay.assert_called_once_with(str(test_integration.id))

    @pytest.mark.asyncio
    async def test_sync_inactive_integration(self, client: AsyncClient, db_session, test_user):
        """Test triggering sync on an inactive integration returns 400."""
        integration = Integration(
            id=uuid.uuid4(),
            user_id=test_user.id,
            type=IntegrationType.GOOGLE_DRIVE,
            name="Google Drive",
            status=IntegrationStatus.INACTIVE,
        )
        db_session.add(integration)
        await db_session.commit()
        response = await client.post(f"/api/integrations/{integration.id}/sync")
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_sync_error_status_integration(self, client: AsyncClient, db_session, test_user):
        """Test triggering sync on an integration with ERROR status returns 400."""
        integration = Integration(
            id=uuid.uuid4(),
            user_id=test_user.id,
            type=IntegrationType.GOOGLE_DRIVE,
            name="Google Drive",
            status=IntegrationStatus.ERROR,
            last_error="Token expired",
        )
        db_session.add(integration)
        await db_session.commit()
        response = await client.post(f"/api/integrations/{integration.id}/sync")
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_sync_pending_integration(self, client: AsyncClient, db_session, test_user):
        """Test triggering sync on a pending integration returns 400."""
        integration = Integration(
            id=uuid.uuid4(),
            user_id=test_user.id,
            type=IntegrationType.GOOGLE_DRIVE,
            name="Google Drive",
            status=IntegrationStatus.PENDING,
        )
        db_session.add(integration)
        await db_session.commit()
        response = await client.post(f"/api/integrations/{integration.id}/sync")
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_sync_nonexistent(self, client: AsyncClient, test_user):
        """Test triggering sync on a non-existent integration returns 404."""
        response = await client.post(f"/api/integrations/{uuid.uuid4()}/sync")
        assert response.status_code == 404


class TestGoogleDriveAuthUrl:
    """Tests for GET /api/integrations/google-drive/auth-url endpoint."""

    @pytest.mark.asyncio
    async def test_get_auth_url(self, client: AsyncClient, test_user):
        """Test getting a Google Drive OAuth authorization URL."""
        response = await client.get("/api/integrations/google-drive/auth-url")
        assert response.status_code == 200
        data = response.json()
        assert "auth_url" in data
        assert "state" in data
        assert "accounts.google.com" in data["auth_url"]

    @pytest.mark.asyncio
    async def test_auth_url_contains_required_params(self, client: AsyncClient, test_user):
        """Test that the auth URL contains required OAuth parameters."""
        response = await client.get("/api/integrations/google-drive/auth-url")
        assert response.status_code == 200
        data = response.json()
        auth_url = data["auth_url"]
        assert "client_id=" in auth_url
        assert "redirect_uri=" in auth_url
        assert "response_type=code" in auth_url
        assert "access_type=offline" in auth_url
        assert "prompt=consent" in auth_url

    @pytest.mark.asyncio
    async def test_auth_url_state_is_unique(self, client: AsyncClient, test_user):
        """Test that each auth URL request generates a unique state token."""
        response1 = await client.get("/api/integrations/google-drive/auth-url")
        response2 = await client.get("/api/integrations/google-drive/auth-url")
        state1 = response1.json()["state"]
        state2 = response2.json()["state"]
        assert state1 != state2


class TestGoogleDriveCallback:
    """Tests for POST /api/integrations/google-drive/callback endpoint."""

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_success(self, mock_client_class, client: AsyncClient, test_user):
        """Test successful Google Drive OAuth callback creates integration."""
        # Mock httpx response for token exchange
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "new_access_token",
            "refresh_token": "new_refresh_token",
        }
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/google-drive/callback",
            json={"code": "test_auth_code", "state": "test_state"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "google_drive"
        assert data["status"] == "active"
        assert data["name"] == "Google Drive"

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_auth_failure(self, mock_client_class, client: AsyncClient, test_user):
        """Test Google Drive OAuth callback with bad auth code returns 401."""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/google-drive/callback",
            json={"code": "bad_code"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_updates_existing_integration(
        self, mock_client_class, client: AsyncClient, test_integration
    ):
        """Test callback updates tokens on an existing integration rather than creating a new one."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "updated_access_token",
            "refresh_token": "updated_refresh_token",
        }
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/google-drive/callback",
            json={"code": "new_code", "state": "new_state"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(test_integration.id)
        assert data["status"] == "active"

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_token_exchange_server_error(
        self, mock_client_class, client: AsyncClient, test_user
    ):
        """Test callback when Google returns a server error for token exchange."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/google-drive/callback",
            json={"code": "some_code", "state": "some_state"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_callback_missing_code(self, client: AsyncClient, test_user):
        """Test callback with missing code field returns 422."""
        response = await client.post(
            "/api/integrations/google-drive/callback",
            json={"state": "test_state"},
        )
        assert response.status_code == 422


class TestGoogleDriveFolders:
    """Tests for GET /api/integrations/google-drive/folders endpoint."""

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.google_drive_service")
    async def test_list_folders(self, mock_drive, client: AsyncClient, test_integration):
        """Test listing Google Drive folders for an active integration."""
        mock_drive.list_folder_contents = AsyncMock(return_value={
            "folder_id": "root",
            "files": [],
            "folders": [{"id": "f1", "name": "Folder 1"}],
            "total_files": 0,
            "total_folders": 1,
        })
        response = await client.get("/api/integrations/google-drive/folders")
        assert response.status_code == 200
        data = response.json()
        assert data["folder_id"] == "root"
        assert len(data["folders"]) == 1
        assert data["folders"][0]["name"] == "Folder 1"

    @pytest.mark.asyncio
    async def test_list_folders_no_integration(self, client: AsyncClient, test_user):
        """Test listing folders when no Google Drive integration exists returns 404."""
        response = await client.get("/api/integrations/google-drive/folders")
        assert response.status_code == 404

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.google_drive_service")
    async def test_list_folders_with_folder_id(self, mock_drive, client: AsyncClient, test_integration):
        """Test listing contents of a specific folder by ID."""
        mock_drive.list_folder_contents = AsyncMock(return_value={
            "folder_id": "specific_folder",
            "files": [{"id": "file1", "name": "audio.mp3", "mime_type": "audio/mpeg"}],
            "folders": [],
            "total_files": 1,
            "total_folders": 0,
        })
        response = await client.get("/api/integrations/google-drive/folders?folder_id=specific_folder")
        assert response.status_code == 200
        data = response.json()
        assert data["folder_id"] == "specific_folder"
        assert len(data["files"]) == 1

    @pytest.mark.asyncio
    async def test_list_folders_inactive_integration(
        self, client: AsyncClient, db_session, test_user
    ):
        """Test listing folders when integration is inactive returns 404."""
        integration = Integration(
            id=uuid.uuid4(),
            user_id=test_user.id,
            type=IntegrationType.GOOGLE_DRIVE,
            name="Google Drive",
            status=IntegrationStatus.INACTIVE,
            access_token="test_token",
        )
        db_session.add(integration)
        await db_session.commit()
        response = await client.get("/api/integrations/google-drive/folders")
        assert response.status_code == 404


class TestGoogleDriveConfig:
    """Tests for PUT /api/integrations/google-drive/config endpoint."""

    @pytest.mark.asyncio
    async def test_update_config(self, client: AsyncClient, test_integration):
        """Test updating Google Drive integration configuration."""
        response = await client.put(
            "/api/integrations/google-drive/config",
            json={
                "watch_folders": ["folder1", "folder2"],
                "auto_process": True,
                "file_types": ["audio/mpeg"],
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data

    @pytest.mark.asyncio
    async def test_update_config_no_integration(self, client: AsyncClient, test_user):
        """Test updating config when no Google Drive integration exists returns 404."""
        response = await client.put(
            "/api/integrations/google-drive/config",
            json={"watch_folders": []},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_config_persists(self, client: AsyncClient, test_integration):
        """Test that config update is persisted and visible on subsequent GET."""
        new_config = {
            "watch_folders": ["new_folder1", "new_folder2"],
            "auto_process": False,
            "file_types": ["audio/wav", "video/mp4"],
        }
        await client.put(
            "/api/integrations/google-drive/config",
            json=new_config,
        )
        # Verify the config was saved by fetching the integration
        response = await client.get(f"/api/integrations/{test_integration.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["config_json"]["watch_folders"] == ["new_folder1", "new_folder2"]
        assert data["config_json"]["auto_process"] is False

    @pytest.mark.asyncio
    async def test_update_config_empty_watch_folders(self, client: AsyncClient, test_integration):
        """Test updating config with empty watch folders list."""
        response = await client.put(
            "/api/integrations/google-drive/config",
            json={"watch_folders": []},
        )
        assert response.status_code == 200


class TestSalesforceAuthUrl:
    """Tests for GET /api/integrations/salesforce/auth-url endpoint."""

    @pytest.mark.asyncio
    async def test_get_auth_url(self, client: AsyncClient, test_user):
        """Test getting a Salesforce OAuth authorization URL."""
        response = await client.get("/api/integrations/salesforce/auth-url")
        assert response.status_code == 200
        data = response.json()
        assert "auth_url" in data
        assert "state" in data
        assert "login.salesforce.com" in data["auth_url"]

    @pytest.mark.asyncio
    async def test_auth_url_contains_required_params(self, client: AsyncClient, test_user):
        """Test that the Salesforce auth URL contains required OAuth parameters."""
        response = await client.get("/api/integrations/salesforce/auth-url")
        assert response.status_code == 200
        data = response.json()
        auth_url = data["auth_url"]
        assert "response_type=code" in auth_url
        assert "client_id=" in auth_url
        assert "redirect_uri=" in auth_url

    @pytest.mark.asyncio
    async def test_auth_url_state_is_unique(self, client: AsyncClient, test_user):
        """Test that each Salesforce auth URL request generates a unique state token."""
        response1 = await client.get("/api/integrations/salesforce/auth-url")
        response2 = await client.get("/api/integrations/salesforce/auth-url")
        state1 = response1.json()["state"]
        state2 = response2.json()["state"]
        assert state1 != state2


class TestSalesforceCallback:
    """Tests for POST /api/integrations/salesforce/callback endpoint."""

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_success(self, mock_client_class, client: AsyncClient, test_user):
        """Test successful Salesforce OAuth callback creates integration."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "sf_new_access_token",
            "refresh_token": "sf_new_refresh_token",
            "instance_url": "https://na1.salesforce.com",
        }
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/salesforce/callback",
            json={"code": "sf_auth_code", "state": "test_state"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "salesforce"
        assert data["status"] == "active"
        assert data["name"] == "Salesforce"

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_auth_failure(self, mock_client_class, client: AsyncClient, test_user):
        """Test Salesforce OAuth callback with bad auth code returns 401."""
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/salesforce/callback",
            json={"code": "bad_sf_code"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_callback_updates_existing_integration(
        self, mock_client_class, client: AsyncClient, sf_integration
    ):
        """Test callback updates tokens on existing Salesforce integration."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "updated_sf_access_token",
            "refresh_token": "updated_sf_refresh_token",
            "instance_url": "https://na2.salesforce.com",
        }
        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_client_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_class.return_value = mock_client_instance

        response = await client.post(
            "/api/integrations/salesforce/callback",
            json={"code": "new_sf_code", "state": "new_state"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(sf_integration.id)
        assert data["status"] == "active"

    @pytest.mark.asyncio
    async def test_callback_missing_code(self, client: AsyncClient, test_user):
        """Test Salesforce callback with missing code field returns 422."""
        response = await client.post(
            "/api/integrations/salesforce/callback",
            json={"state": "test_state"},
        )
        assert response.status_code == 422


class TestSalesforceTest:
    """Tests for POST /api/integrations/salesforce/test endpoint."""

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_connection_success(self, mock_sf, client: AsyncClient, sf_integration):
        """Test successful Salesforce connection test."""
        mock_sf.test_connection = AsyncMock(return_value={
            "success": True,
            "organization": {"Name": "Test Org"},
        })
        response = await client.post("/api/integrations/salesforce/test")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["message"] == "Connection successful"

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_connection_failure(self, mock_sf, client: AsyncClient, sf_integration):
        """Test failed Salesforce connection test."""
        mock_sf.test_connection = AsyncMock(return_value={
            "success": False,
            "error": "Authentication failed",
        })
        response = await client.post("/api/integrations/salesforce/test")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "failed" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_connection_no_integration(self, client: AsyncClient, test_user):
        """Test Salesforce connection test with no integration returns 404."""
        response = await client.post("/api/integrations/salesforce/test")
        assert response.status_code == 404


class TestSalesforceConfig:
    """Tests for PUT /api/integrations/salesforce/config endpoint."""

    @pytest.mark.asyncio
    async def test_update_config(self, client: AsyncClient, sf_integration):
        """Test updating Salesforce integration configuration."""
        response = await client.put(
            "/api/integrations/salesforce/config",
            json={
                "instance_url": "https://test.salesforce.com",
                "object_type": "Note",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "message" in data

    @pytest.mark.asyncio
    async def test_update_config_no_integration(self, client: AsyncClient, test_user):
        """Test updating config when no Salesforce integration exists returns 404."""
        response = await client.put(
            "/api/integrations/salesforce/config",
            json={"instance_url": "https://x.salesforce.com", "object_type": "Task"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_config_preserves_instance_url(
        self, client: AsyncClient, sf_integration
    ):
        """Test that updating config preserves instance_url from current config."""
        response = await client.put(
            "/api/integrations/salesforce/config",
            json={
                "instance_url": "https://new-instance.salesforce.com",
                "object_type": "Note",
                "field_mappings": {"subject": "Subject"},
            },
        )
        assert response.status_code == 200
        # Fetch integration to verify
        response = await client.get(f"/api/integrations/{sf_integration.id}")
        assert response.status_code == 200
        data = response.json()
        # instance_url is preserved from current config
        assert data["config_json"]["instance_url"] == "https://test.salesforce.com"
        assert data["config_json"]["object_type"] == "Note"

    @pytest.mark.asyncio
    async def test_update_config_with_field_mappings(self, client: AsyncClient, sf_integration):
        """Test updating Salesforce config with custom field mappings."""
        response = await client.put(
            "/api/integrations/salesforce/config",
            json={
                "instance_url": "https://test.salesforce.com",
                "object_type": "Task",
                "field_mappings": {
                    "transcript": "Description",
                    "filename": "Subject",
                },
            },
        )
        assert response.status_code == 200


class TestSalesforceSearch:
    """Tests for POST /api/integrations/salesforce/search endpoint."""

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_search(self, mock_sf, client: AsyncClient, sf_integration):
        """Test searching Salesforce records."""
        mock_sf.search_records = AsyncMock(return_value=[
            {"id": "001x", "name": "Test Account", "type": "Account"},
        ])
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=test"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["records"]) == 1
        assert data["records"][0]["name"] == "Test Account"

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_search_empty_results(self, mock_sf, client: AsyncClient, sf_integration):
        """Test searching Salesforce records with no results."""
        mock_sf.search_records = AsyncMock(return_value=[])
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=nonexistent"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["records"]) == 0

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_search_multiple_results(self, mock_sf, client: AsyncClient, sf_integration):
        """Test searching Salesforce returns multiple records."""
        mock_sf.search_records = AsyncMock(return_value=[
            {"id": "001x", "name": "Acme Corp", "type": "Account"},
            {"id": "003x", "name": "John Acme", "type": "Contact"},
            {"id": "006x", "name": "Acme Deal", "type": "Opportunity"},
        ])
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=acme"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["records"]) == 3

    @pytest.mark.asyncio
    @patch("app.api.routes.integrations.salesforce_service")
    async def test_search_with_object_types(self, mock_sf, client: AsyncClient, sf_integration):
        """Test searching Salesforce with specific object types."""
        mock_sf.search_records = AsyncMock(return_value=[
            {"id": "001x", "name": "Test Account", "type": "Account"},
        ])
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=test&object_types=Account&object_types=Contact"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["records"]) == 1

    @pytest.mark.asyncio
    async def test_search_no_integration(self, client: AsyncClient, test_user):
        """Test searching Salesforce with no integration returns 404."""
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=test"
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_search_inactive_integration(
        self, client: AsyncClient, db_session, test_user
    ):
        """Test searching Salesforce with an inactive integration returns 404."""
        integration = Integration(
            id=uuid.uuid4(),
            user_id=test_user.id,
            type=IntegrationType.SALESFORCE,
            name="Salesforce",
            status=IntegrationStatus.INACTIVE,
            access_token="sf_token",
            config_json={"instance_url": "https://test.salesforce.com", "object_type": "Task"},
        )
        db_session.add(integration)
        await db_session.commit()
        response = await client.post(
            "/api/integrations/salesforce/search?search_term=test"
        )
        assert response.status_code == 404
