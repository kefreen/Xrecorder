"""Tests for admin endpoints."""

import uuid

import pytest
from httpx import AsyncClient

from app.models.transcription import Transcription
from app.models.user import User


@pytest.mark.asyncio
async def test_admin_dashboard_success(
    client: AsyncClient,
    system_user: User,
):
    """Test admin dashboard."""
    response = await client.get("/api/admin/dashboard")

    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert "transcriptions" in data
    assert "system" in data


@pytest.mark.asyncio
async def test_admin_metrics(
    client: AsyncClient,
    system_user: User,
):
    """Test admin metrics endpoint."""
    response = await client.get("/api/admin/metrics")

    assert response.status_code == 200
    data = response.json()
    assert "period_days" in data
    assert "daily_stats" in data


@pytest.mark.asyncio
async def test_admin_metrics_custom_days(
    client: AsyncClient,
    system_user: User,
):
    """Test admin metrics with custom day range."""
    response = await client.get("/api/admin/metrics?days=7")

    assert response.status_code == 200
    data = response.json()
    assert data["period_days"] == 7


@pytest.mark.asyncio
async def test_admin_list_users(
    client: AsyncClient,
    system_user: User,
):
    """Test listing users as admin."""
    response = await client.get("/api/admin/users")

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_admin_list_users_pagination(
    client: AsyncClient,
    system_user: User,
):
    """Test user list pagination."""
    response = await client.get("/api/admin/users?page=1&page_size=10")

    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["page_size"] == 10


@pytest.mark.asyncio
async def test_admin_update_nonexistent_user(
    client: AsyncClient,
    system_user: User,
):
    """Test updating a non-existent user."""
    fake_id = uuid.uuid4()
    response = await client.put(
        f"/api/admin/users/{fake_id}",
        json={"name": "New Name"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_admin_health_check(
    client: AsyncClient,
    system_user: User,
):
    """Test admin health check endpoint."""
    response = await client.get("/api/admin/health")

    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "components" in data
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_admin_config(
    client: AsyncClient,
    system_user: User,
):
    """Test admin config endpoint."""
    response = await client.get("/api/admin/config")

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
    system_user: User,
):
    """Test listing LLM providers."""
    response = await client.get("/api/admin/llm-providers")

    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    assert "default" in data


@pytest.mark.asyncio
async def test_admin_failed_transcriptions(
    client: AsyncClient,
    failed_transcription: Transcription,
):
    """Test listing failed transcriptions."""
    response = await client.get("/api/admin/failed-transcriptions")

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_admin_retry_transcription(
    client: AsyncClient,
    failed_transcription: Transcription,
    monkeypatch,
):
    """Test admin retry of failed transcription."""
    from app.workers import tasks
    monkeypatch.setattr(tasks.process_transcription, "delay", lambda x: None)

    response = await client.post(
        f"/api/admin/failed-transcriptions/{failed_transcription.id}/retry"
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
