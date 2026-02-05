"""Tests for authentication endpoints."""

import pytest
from httpx import AsyncClient

from app.models.user import User


@pytest.mark.asyncio
async def test_google_login_url(client: AsyncClient):
    """Test getting Google OAuth login URL."""
    response = await client.get("/api/auth/google/login")

    assert response.status_code == 200
    data = response.json()
    assert "auth_url" in data
    assert "state" in data
    assert "accounts.google.com" in data["auth_url"]


@pytest.mark.asyncio
async def test_get_current_user_unauthorized(client: AsyncClient):
    """Test getting current user without authentication."""
    response = await client.get("/api/auth/me")

    assert response.status_code == 403  # HTTPBearer returns 403 for missing token


@pytest.mark.asyncio
async def test_get_current_user_authenticated(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test getting current user with valid token."""
    response = await client.get("/api/auth/me", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_user.email
    assert data["name"] == test_user.name


@pytest.mark.asyncio
async def test_get_current_user_invalid_token(client: AsyncClient):
    """Test getting current user with invalid token."""
    headers = {"Authorization": "Bearer invalid_token"}
    response = await client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test refreshing JWT token."""
    response = await client.post("/api/auth/refresh", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "expires_in" in data


@pytest.mark.asyncio
async def test_logout(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test logout endpoint."""
    response = await client.post("/api/auth/logout", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "logged out" in data["message"].lower()


@pytest.mark.asyncio
async def test_google_callback_invalid_code(client: AsyncClient):
    """Test Google callback with invalid code."""
    response = await client.get("/api/auth/google/callback?code=invalid_code")

    # Should fail when trying to exchange the code
    assert response.status_code in [401, 500]
