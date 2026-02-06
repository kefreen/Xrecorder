"""Tests for Salesforce service."""

import pytest
from unittest.mock import MagicMock, patch

from app.services.salesforce import SalesforceService
from app.models.integration import Integration, IntegrationStatus, IntegrationType


def _make_integration(**kwargs):
    """Create a mock Integration."""
    integration = MagicMock(spec=Integration)
    integration.access_token = kwargs.get("access_token", "test_token")
    integration.refresh_token = kwargs.get("refresh_token", "test_refresh")
    integration.config_json = kwargs.get("config_json", {
        "instance_url": "https://test.salesforce.com",
        "object_type": "Task",
    })
    return integration


class TestGetClient:
    def test_no_access_token_raises(self):
        service = SalesforceService()
        integration = _make_integration(access_token=None)
        with pytest.raises(ValueError, match="No access token"):
            service._get_client(integration)

    def test_no_instance_url_raises(self):
        service = SalesforceService()
        integration = _make_integration(config_json={})
        with pytest.raises(ValueError, match="No Salesforce instance URL"):
            service._get_client(integration)


class TestCreateTask:
    @pytest.mark.asyncio
    @patch("app.services.salesforce.Salesforce")
    async def test_create_task_success(self, mock_sf_class):
        mock_sf = MagicMock()
        mock_sf.Task.create.return_value = {"success": True, "id": "001x", "errors": []}
        mock_sf_class.return_value = mock_sf

        service = SalesforceService()
        integration = _make_integration()
        result = await service.create_task(integration, "Test Subject", "Test Description")
        assert result["success"] is True
        assert result["id"] == "001x"


class TestSearchRecords:
    @pytest.mark.asyncio
    @patch("app.services.salesforce.Salesforce")
    async def test_search_success(self, mock_sf_class):
        mock_sf = MagicMock()
        mock_sf.search.return_value = {
            "searchRecords": [
                {"Id": "001x", "Name": "Test", "attributes": {"type": "Account"}}
            ]
        }
        mock_sf_class.return_value = mock_sf

        service = SalesforceService()
        integration = _make_integration()
        result = await service.search_records(integration, "test")
        assert len(result) == 1
        assert result[0]["name"] == "Test"


class TestTestConnection:
    @pytest.mark.asyncio
    @patch("app.services.salesforce.Salesforce")
    async def test_connection_success(self, mock_sf_class):
        mock_sf = MagicMock()
        mock_sf.query.return_value = {"records": [{"Id": "x", "Name": "Test Org"}]}
        mock_sf_class.return_value = mock_sf

        service = SalesforceService()
        integration = _make_integration()
        result = await service.test_connection(integration)
        assert result["success"] is True

    @pytest.mark.asyncio
    @patch("app.services.salesforce.Salesforce")
    async def test_connection_auth_failure(self, mock_sf_class):
        from simple_salesforce import SalesforceAuthenticationFailed
        mock_sf_class.side_effect = SalesforceAuthenticationFailed(401, "Authentication failed")

        service = SalesforceService()
        integration = _make_integration()
        result = await service.test_connection(integration)
        assert result["success"] is False


class TestSync:
    def test_auto_sync_disabled(self):
        service = SalesforceService()
        integration = _make_integration(config_json={"auto_sync": False})
        result = service.sync(integration)
        assert result["status"] == "auto_sync_disabled"
