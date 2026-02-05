"""Tests for local email/password authentication."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.models.user import AuthProvider, User, UserRole


@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    """Test user registration with email and password."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "newuser@example.com",
            "name": "New User",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "User registered successfully"
    assert data["user"]["email"] == "newuser@example.com"
    assert data["user"]["name"] == "New User"
    assert "id" in data["user"]


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, db_session: AsyncSession):
    """Test registration with already existing email."""
    # Create existing user
    existing_user = User(
        email="existing@example.com",
        name="Existing User",
        hashed_password=get_password_hash("password123"),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.USER,
        is_active=True,
        email_verified=False,
    )
    db_session.add(existing_user)
    await db_session.commit()

    # Try to register with same email
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "existing@example.com",
            "name": "Another User",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient):
    """Test registration with weak password."""
    # Too short
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "user@example.com",
            "name": "Test User",
            "password": "Short1",
        },
    )
    assert response.status_code == 422

    # No uppercase
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "user@example.com",
            "name": "Test User",
            "password": "lowercase123",
        },
    )
    assert response.status_code == 422

    # No lowercase
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "user@example.com",
            "name": "Test User",
            "password": "UPPERCASE123",
        },
    )
    assert response.status_code == 422

    # No digit
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "user@example.com",
            "name": "Test User",
            "password": "NoDigitsHere",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_invalid_email(client: AsyncClient):
    """Test registration with invalid email format."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "not-an-email",
            "name": "Test User",
            "password": "SecurePass123",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_short_name(client: AsyncClient):
    """Test registration with too short name."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "user@example.com",
            "name": "A",
            "password": "SecurePass123",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, db_session: AsyncSession):
    """Test successful login with email and password."""
    # Create user with password
    user = User(
        email="login@example.com",
        name="Login User",
        hashed_password=get_password_hash("SecurePass123"),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.USER,
        is_active=True,
        email_verified=False,
    )
    db_session.add(user)
    await db_session.commit()

    # Login
    response = await client.post(
        "/api/auth/login",
        json={
            "email": "login@example.com",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "expires_in" in data
    assert data["user"]["email"] == "login@example.com"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, db_session: AsyncSession):
    """Test login with wrong password."""
    # Create user with password
    user = User(
        email="wrongpass@example.com",
        name="Wrong Pass User",
        hashed_password=get_password_hash("CorrectPass123"),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.USER,
        is_active=True,
        email_verified=False,
    )
    db_session.add(user)
    await db_session.commit()

    # Login with wrong password
    response = await client.post(
        "/api/auth/login",
        json={
            "email": "wrongpass@example.com",
            "password": "WrongPass123",
        },
    )

    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    """Test login with non-existent email."""
    response = await client.post(
        "/api/auth/login",
        json={
            "email": "nonexistent@example.com",
            "password": "AnyPass123",
        },
    )

    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_google_only_user(client: AsyncClient, test_user: User):
    """Test login attempt for Google-only user (no password)."""
    # test_user from conftest has no hashed_password
    response = await client.post(
        "/api/auth/login",
        json={
            "email": test_user.email,
            "password": "AnyPass123",
        },
    )

    assert response.status_code == 401
    assert "Google authentication" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_disabled_user(client: AsyncClient, db_session: AsyncSession):
    """Test login with disabled account."""
    # Create disabled user
    user = User(
        email="disabled@example.com",
        name="Disabled User",
        hashed_password=get_password_hash("SecurePass123"),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.USER,
        is_active=False,
        email_verified=False,
    )
    db_session.add(user)
    await db_session.commit()

    # Try to login
    response = await client.post(
        "/api/auth/login",
        json={
            "email": "disabled@example.com",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]


@pytest.mark.asyncio
async def test_register_then_login(client: AsyncClient):
    """Test complete registration and login flow."""
    # Register
    register_response = await client.post(
        "/api/auth/register",
        json={
            "email": "fullflow@example.com",
            "name": "Full Flow User",
            "password": "SecurePass123",
        },
    )
    assert register_response.status_code == 200

    # Login
    login_response = await client.post(
        "/api/auth/login",
        json={
            "email": "fullflow@example.com",
            "password": "SecurePass123",
        },
    )
    assert login_response.status_code == 200

    # Use token to access protected endpoint
    token = login_response.json()["access_token"]
    me_response = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "fullflow@example.com"
