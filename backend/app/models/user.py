"""User model."""

from enum import Enum as PyEnum

from sqlalchemy import Boolean, Column, Enum, String
from sqlalchemy.orm import relationship

from app.models.base import Base


class UserRole(str, PyEnum):
    """User role enumeration."""
    ADMIN = "admin"
    USER = "user"


class AuthProvider(str, PyEnum):
    """Authentication provider enumeration."""
    LOCAL = "local"
    GOOGLE = "google"


class User(Base):
    """User model for authentication and authorization."""

    __tablename__ = "users"

    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=True)  # For local auth
    google_id = Column(String(255), unique=True, index=True, nullable=True)  # For Google auth
    picture = Column(String(500), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    auth_provider = Column(Enum(AuthProvider), default=AuthProvider.LOCAL, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)

    # Relationships
    transcriptions = relationship("Transcription", back_populates="user", lazy="dynamic")
    integrations = relationship("Integration", back_populates="user", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<User {self.email}>"

    @property
    def is_admin(self) -> bool:
        """Check if user is an admin."""
        return self.role == UserRole.ADMIN

    @property
    def has_password(self) -> bool:
        """Check if user has a password set."""
        return self.hashed_password is not None
