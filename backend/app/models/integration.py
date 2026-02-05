"""Integration model for external service connections."""

from enum import Enum as PyEnum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.models.base import Base


class IntegrationType(str, PyEnum):
    """Integration type enumeration."""
    GOOGLE_DRIVE = "google_drive"
    SALESFORCE = "salesforce"


class IntegrationStatus(str, PyEnum):
    """Integration status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    PENDING = "pending"


class Integration(Base):
    """Integration model for external service connections."""

    __tablename__ = "integrations"

    # User relationship
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    user = relationship("User", back_populates="integrations")

    # Integration details
    type = Column(Enum(IntegrationType), nullable=False)
    name = Column(String(255), nullable=False)
    status = Column(Enum(IntegrationStatus), default=IntegrationStatus.PENDING, nullable=False)

    # Configuration (encrypted in production)
    config_json = Column(JSONB, nullable=True)
    # Example configs:
    # Google Drive: {"folder_id": "xxx", "watch_folders": ["folder1", "folder2"]}
    # Salesforce: {"instance_url": "xxx", "object_type": "Task"}

    # OAuth tokens (encrypted in production)
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)

    # Sync metadata
    last_sync_at = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    sync_count = Column(JSONB, default={"success": 0, "failed": 0})

    def __repr__(self) -> str:
        return f"<Integration {self.type} ({self.status})>"

    @property
    def is_active(self) -> bool:
        """Check if integration is active."""
        return self.status == IntegrationStatus.ACTIVE

    @property
    def needs_reauth(self) -> bool:
        """Check if integration needs re-authentication."""
        if not self.token_expires_at:
            return True
        return datetime.now(timezone.utc) > self.token_expires_at

    def mark_active(self) -> None:
        """Mark integration as active."""
        self.status = IntegrationStatus.ACTIVE
        self.last_error = None

    def mark_error(self, error_message: str) -> None:
        """Mark integration with error."""
        self.status = IntegrationStatus.ERROR
        self.last_error = error_message

    def update_sync(self, success: bool = True) -> None:
        """Update sync metadata."""
        self.last_sync_at = datetime.now(timezone.utc)
        if success:
            self.sync_count["success"] = self.sync_count.get("success", 0) + 1
        else:
            self.sync_count["failed"] = self.sync_count.get("failed", 0) + 1
