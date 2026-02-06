"""Tests for authentication endpoints (auth removed - tests simplified)."""

import pytest
from httpx import AsyncClient

from app.models.user import User


@pytest.mark.asyncio
async def test_get_current_user(client: AsyncClient, system_user: User):
    """Test getting current user (returns system user)."""
    response = await client.get("/api/auth/me")

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == system_user.email
    assert data["name"] == system_user.name


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient, system_user: User):
    """Test refreshing JWT token."""
    response = await client.post("/api/auth/refresh")

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "expires_in" in data


@pytest.mark.asyncio
async def test_logout(client: AsyncClient, system_user: User):
    """Test logout endpoint."""
    response = await client.post("/api/auth/logout")

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "logged out" in data["message"].lower()
