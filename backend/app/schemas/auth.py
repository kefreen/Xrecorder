"""Authentication schemas."""

import re
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, field_validator


class Token(BaseModel):
    """Schema for JWT token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class TokenPayload(BaseModel):
    """Schema for JWT token payload."""
    sub: str  # user_id
    email: EmailStr
    name: str
    role: str
    exp: int  # expiration timestamp


class GoogleAuthURL(BaseModel):
    """Schema for Google OAuth URL response."""
    auth_url: str
    state: Optional[str] = None


class GoogleCallback(BaseModel):
    """Schema for Google OAuth callback."""
    code: str
    state: Optional[str] = None


class GoogleTokenResponse(BaseModel):
    """Schema for Google token exchange response."""
    access_token: str
    refresh_token: Optional[str] = None
    id_token: str
    token_type: str
    expires_in: int
    scope: str


class GoogleUserInfo(BaseModel):
    """Schema for Google user info."""
    google_id: str
    email: EmailStr
    name: str
    picture: Optional[str] = None
    email_verified: bool = False


class UserInfoResponse(BaseModel):
    """Schema for user info in login response."""
    id: UUID
    email: EmailStr
    name: str
    picture: Optional[str] = None
    role: str


class LoginResponse(BaseModel):
    """Schema for login response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserInfoResponse


class RefreshTokenRequest(BaseModel):
    """Schema for refresh token request."""
    refresh_token: str


class LogoutResponse(BaseModel):
    """Schema for logout response."""
    message: str = "Successfully logged out"


class UserRegister(BaseModel):
    """Schema for user registration with email/password."""
    email: EmailStr
    name: str
    password: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters long")
        if len(v) > 100:
            raise ValueError("Name must be at most 100 characters long")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters long")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLogin(BaseModel):
    """Schema for user login with email/password."""
    email: EmailStr
    password: str


class RegisterResponse(BaseModel):
    """Schema for registration response."""
    message: str = "User registered successfully"
    user: UserInfoResponse
