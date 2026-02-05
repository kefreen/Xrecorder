"""Authentication routes for Google SSO."""

import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select

from app.api.deps import DBSession, CurrentUser
from app.core.config import settings

# Rate limiter for auth routes
limiter = Limiter(key_func=get_remote_address)
from app.core.security import (
    create_access_token,
    exchange_google_code,
    get_google_auth_url,
    get_google_user_info,
    get_password_hash,
    verify_password,
)
from app.models.user import AuthProvider, User, UserRole
from app.schemas.auth import (
    GoogleAuthURL,
    GoogleCallback,
    LoginResponse,
    LogoutResponse,
    RegisterResponse,
    Token,
    UserInfoResponse,
    UserLogin,
    UserRegister,
)
from app.schemas.user import UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse)
@limiter.limit("5/minute")
async def register(
    request: Request,
    user_data: UserRegister,
    db: DBSession,
):
    """Register a new user with email and password."""
    # Check if email already exists
    result = await db.execute(
        select(User).where(User.email == user_data.email)
    )
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create new user with hashed password
    user = User(
        email=user_data.email,
        name=user_data.name,
        hashed_password=get_password_hash(user_data.password),
        auth_provider=AuthProvider.LOCAL,
        role=UserRole.USER,
        is_active=True,
        email_verified=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return RegisterResponse(
        message="User registered successfully",
        user=UserInfoResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            picture=user.picture,
            role=user.role.value,
        ),
    )


@router.post("/login", response_model=LoginResponse)
@limiter.limit("10/minute")
async def login(
    request: Request,
    credentials: UserLogin,
    db: DBSession,
):
    """Login with email and password."""
    # Find user by email
    result = await db.execute(
        select(User).where(User.email == credentials.email)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check if user has a password (local auth)
    if not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account uses Google authentication. Please login with Google.",
        )

    # Verify password
    if not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    # Create JWT token
    token_data = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role.value,
    }
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jwt_token = create_access_token(data=token_data, expires_delta=expires_delta)

    return LoginResponse(
        access_token=jwt_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserInfoResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            picture=user.picture,
            role=user.role.value,
        ),
    )


@router.get("/google/login", response_model=GoogleAuthURL)
@limiter.limit("30/minute")
async def google_login(request: Request):
    """Get Google OAuth login URL."""
    state = secrets.token_urlsafe(32)
    auth_url = get_google_auth_url(state=state)

    return GoogleAuthURL(auth_url=auth_url, state=state)


@router.get("/google/callback", response_model=LoginResponse)
@limiter.limit("10/minute")
async def google_callback(
    request: Request,
    code: Annotated[str, Query(...)],
    db: DBSession,
    state: Annotated[str | None, Query()] = None,
):
    """Handle Google OAuth callback."""
    # Exchange code for tokens
    tokens = await exchange_google_code(code)

    # Get user info from Google
    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Failed to get access token from Google",
        )

    google_user = await get_google_user_info(access_token)

    # Find or create user
    result = await db.execute(
        select(User).where(User.google_id == google_user["sub"])
    )
    user = result.scalar_one_or_none()

    if not user:
        # Check if user exists with the same email (registered locally)
        email_result = await db.execute(
            select(User).where(User.email == google_user["email"])
        )
        existing_email_user = email_result.scalar_one_or_none()

        if existing_email_user:
            # Link Google account to existing local user
            existing_email_user.google_id = google_user["sub"]
            existing_email_user.picture = google_user.get("picture", existing_email_user.picture)
            existing_email_user.email_verified = google_user.get("email_verified", True)
            await db.commit()
            user = existing_email_user
        else:
            # Create new user
            user = User(
                email=google_user["email"],
                name=google_user.get("name", google_user["email"]),
                google_id=google_user["sub"],
                picture=google_user.get("picture"),
                role=UserRole.USER,
                auth_provider=AuthProvider.GOOGLE,
                is_active=True,
                email_verified=google_user.get("email_verified", True),
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
    else:
        # Update user info
        user.name = google_user.get("name", user.name)
        user.picture = google_user.get("picture", user.picture)
        user.email_verified = google_user.get("email_verified", user.email_verified)
        await db.commit()

    # Create JWT token
    token_data = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role.value,
    }
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jwt_token = create_access_token(data=token_data, expires_delta=expires_delta)

    return LoginResponse(
        access_token=jwt_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserInfoResponse(
            id=user.id,
            email=user.email,
            name=user.name,
            picture=user.picture,
            role=user.role.value,
        ),
    )


@router.post("/google/callback", response_model=LoginResponse)
@limiter.limit("10/minute")
async def google_callback_post(
    request: Request,
    callback: GoogleCallback,
    db: DBSession,
):
    """Handle Google OAuth callback (POST method for frontend)."""
    return await google_callback(request=request, code=callback.code, db=db, state=callback.state)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: CurrentUser,
):
    """Get current authenticated user info."""
    return current_user


@router.post("/refresh", response_model=Token)
async def refresh_token(
    current_user: CurrentUser,
):
    """Refresh JWT token."""
    token_data = {
        "sub": str(current_user.id),
        "email": current_user.email,
        "name": current_user.name,
        "role": current_user.role.value,
    }
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jwt_token = create_access_token(data=token_data, expires_delta=expires_delta)

    return Token(
        access_token=jwt_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    current_user: CurrentUser,
):
    """Logout current user."""
    # For JWT-based auth, we just return success
    # Client should discard the token
    return LogoutResponse(message="Successfully logged out")
