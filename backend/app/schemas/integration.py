"""Integration schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel

from app.models.integration import IntegrationStatus, IntegrationType


class IntegrationBase(BaseModel):
    """Base integration schema."""
    type: IntegrationType
    name: str


class IntegrationCreate(IntegrationBase):
    """Schema for creating an integration."""
    config_json: Optional[dict[str, Any]] = None


class IntegrationUpdate(BaseModel):
    """Schema for updating an integration."""
    name: Optional[str] = None
    config_json: Optional[dict[str, Any]] = None
    status: Optional[IntegrationStatus] = None


class IntegrationResponse(IntegrationBase):
    """Schema for integration response."""
    id: UUID
    user_id: UUID
    status: IntegrationStatus
    config_json: Optional[dict[str, Any]] = None
    last_sync_at: Optional[datetime] = None
    last_error: Optional[str] = None
    sync_count: dict[str, int] = {"success": 0, "failed": 0}
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class IntegrationListResponse(BaseModel):
    """Schema for integration list."""
    items: list[IntegrationResponse]
    total: int


# Google Drive specific schemas
class GoogleDriveConfig(BaseModel):
    """Schema for Google Drive integration config."""
    folder_id: Optional[str] = None
    watch_folders: list[str] = []
    auto_process: bool = True
    file_types: list[str] = ["audio/mpeg", "audio/wav", "video/mp4"]


class GoogleDriveFile(BaseModel):
    """Schema for Google Drive file info."""
    id: str
    name: str
    mime_type: str
    size: int
    created_time: datetime
    modified_time: datetime
    web_view_link: Optional[str] = None


class GoogleDriveFolderContents(BaseModel):
    """Schema for Google Drive folder contents."""
    folder_id: str
    folder_name: str
    files: list[GoogleDriveFile]
    total: int


# Salesforce specific schemas
class SalesforceConfig(BaseModel):
    """Schema for Salesforce integration config."""
    instance_url: str
    object_type: str = "Task"  # Task or Note
    default_owner_id: Optional[str] = None
    field_mappings: dict[str, str] = {}


class SalesforceTaskCreate(BaseModel):
    """Schema for creating a Salesforce Task."""
    subject: str
    description: str
    status: str = "Not Started"
    priority: str = "Normal"
    related_to_id: Optional[str] = None  # WhatId
    assigned_to_id: Optional[str] = None  # OwnerId


class SalesforceNoteCreate(BaseModel):
    """Schema for creating a Salesforce Note."""
    title: str
    body: str
    parent_id: str  # Related record ID


class SalesforceResponse(BaseModel):
    """Schema for Salesforce API response."""
    success: bool
    id: Optional[str] = None
    errors: list[str] = []


# OAuth callback schemas
class OAuthCallbackRequest(BaseModel):
    """Schema for OAuth callback."""
    code: str
    state: Optional[str] = None


class IntegrationTestResponse(BaseModel):
    """Schema for integration test result."""
    success: bool
    message: str
    details: Optional[dict[str, Any]] = None
