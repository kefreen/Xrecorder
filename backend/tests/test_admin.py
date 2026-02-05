"""Tests for admin endpoints."""

import uuid

import pytest
from httpx import AsyncClient

from app.models.transcription import Transcription
from app.models.user import User


@pytest.mark.asyncio
async def test_admin_dashboard_requires_admin(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test that admin dashboard requires admin role."""
    response = await client.get("/api/admin/dashboard", headers=auth_headers)

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_dashboard_success(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test admin dashboard with admin user."""
    response = await client.get("/api/admin/dashboard", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert "transcriptions" in data
    assert "system" in data


@pytest.mark.asyncio
async def test_admin_metrics(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test admin metrics endpoint."""
    response = await client.get("/api/admin/metrics", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "period_days" in data
    assert "daily_stats" in data


@pytest.mark.asyncio
async def test_admin_metrics_custom_days(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test admin metrics with custom day range."""
    response = await client.get(
        "/api/admin/metrics?days=7",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["period_days"] == 7


@pytest.mark.asyncio
async def test_admin_list_users(
    client: AsyncClient,
    admin_user: User,
    test_user: User,
    admin_headers: dict,
):
    """Test listing users as admin."""
    response = await client.get("/api/admin/users", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 2  # At least admin and test user


@pytest.mark.asyncio
async def test_admin_list_users_pagination(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test user list pagination."""
    response = await client.get(
        "/api/admin/users?page=1&page_size=10",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["page_size"] == 10


@pytest.mark.asyncio
async def test_admin_update_user(
    client: AsyncClient,
    admin_user: User,
    test_user: User,
    admin_headers: dict,
):
    """Test updating a user as admin."""
    response = await client.put(
        f"/api/admin/users/{test_user.id}",
        json={"name": "Updated Name"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"


@pytest.mark.asyncio
async def test_admin_update_nonexistent_user(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test updating a non-existent user."""
    fake_id = uuid.uuid4()
    response = await client.put(
        f"/api/admin/users/{fake_id}",
        json={"name": "New Name"},
        headers=admin_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_admin_delete_user(
    client: AsyncClient,
    admin_user: User,
    test_user: User,
    admin_headers: dict,
):
    """Test deleting a user as admin."""
    response = await client.delete(
        f"/api/admin/users/{test_user.id}",
        headers=admin_headers,
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_admin_cannot_delete_self(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test that admin cannot delete themselves."""
    response = await client.delete(
        f"/api/admin/users/{admin_user.id}",
        headers=admin_headers,
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_admin_health_check(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test admin health check endpoint."""
    response = await client.get("/api/admin/health", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "components" in data
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_admin_config(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test admin config endpoint."""
    response = await client.get("/api/admin/config", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "app_name" in data
    assert "app_version" in data
    assert "llm_provider" in data
    # Secrets should not be exposed
    assert "JWT_SECRET_KEY" not in str(data)


@pytest.mark.asyncio
async def test_admin_llm_providers(
    client: AsyncClient,
    admin_user: User,
    admin_headers: dict,
):
    """Test listing LLM providers."""
    response = await client.get("/api/admin/llm-providers", headers=admin_headers)

    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    assert "default" in data


@pytest.mark.asyncio
async def test_admin_failed_transcriptions(
    client: AsyncClient,
    admin_user: User,
    failed_transcription: Transcription,
    admin_headers: dict,
):
    """Test listing failed transcriptions."""
    response = await client.get(
        "/api/admin/failed-transcriptions",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_admin_retry_transcription(
    client: AsyncClient,
    admin_user: User,
    failed_transcription: Transcription,
    admin_headers: dict,
    monkeypatch,
):
    """Test admin retry of failed transcription."""
    from app.workers import tasks
    monkeypatch.setattr(tasks.process_transcription, "delay", lambda x: None)

    response = await client.post(
        f"/api/admin/failed-transcriptions/{failed_transcription.id}/retry",
        headers=admin_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
