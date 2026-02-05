"""Integration routes for Google Drive and Salesforce."""

import secrets
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DBSession
from app.core.config import settings
from app.core.logging import get_logger
from app.models.integration import Integration, IntegrationStatus, IntegrationType
from app.schemas.integration import (
    GoogleDriveConfig,
    IntegrationCreate,
    IntegrationListResponse,
    IntegrationResponse,
    IntegrationTestResponse,
    IntegrationUpdate,
    OAuthCallbackRequest,
    SalesforceConfig,
)
from app.services.google_drive import google_drive_service
from app.services.salesforce import salesforce_service
from app.workers.tasks import sync_integration

logger = get_logger(__name__)

router = APIRouter(prefix="/integrations", tags=["Integrations"])


# ============ General Integration Routes ============

@router.get("/", response_model=IntegrationListResponse)
async def list_integrations(
    db: DBSession,
    current_user: CurrentUser,
):
    """List all integrations for the current user."""
    result = await db.execute(
        select(Integration)
        .where(Integration.user_id == current_user.id)
        .order_by(Integration.created_at.desc())
    )
    integrations = result.scalars().all()

    return IntegrationListResponse(
        items=[IntegrationResponse.model_validate(i) for i in integrations],
        total=len(integrations),
    )


@router.get("/{integration_id}", response_model=IntegrationResponse)
async def get_integration(
    integration_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get a specific integration."""
    result = await db.execute(
        select(Integration).where(
            Integration.id == integration_id,
            Integration.user_id == current_user.id,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    return integration


@router.delete("/{integration_id}")
async def delete_integration(
    integration_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Delete an integration."""
    result = await db.execute(
        select(Integration).where(
            Integration.id == integration_id,
            Integration.user_id == current_user.id,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    await db.delete(integration)
    await db.commit()

    return {"message": "Integration deleted successfully"}


@router.post("/{integration_id}/sync")
async def trigger_sync(
    integration_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Trigger a sync for an integration."""
    result = await db.execute(
        select(Integration).where(
            Integration.id == integration_id,
            Integration.user_id == current_user.id,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )

    if integration.status != IntegrationStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Integration is not active",
        )

    # Queue sync task
    sync_integration.delay(str(integration_id))

    return {"message": "Sync queued", "integration_id": str(integration_id)}


# ============ Google Drive Routes ============

@router.get("/google-drive/auth-url")
async def get_google_drive_auth_url(
    current_user: CurrentUser,
):
    """Get Google Drive OAuth authorization URL."""
    state = secrets.token_urlsafe(32)

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": f"{settings.GOOGLE_REDIRECT_URI.replace('/callback', '/drive/callback')}",
        "response_type": "code",
        "scope": " ".join(google_drive_service.SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }

    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + "&".join(
        f"{k}={v}" for k, v in params.items()
    )

    return {"auth_url": auth_url, "state": state}


@router.post("/google-drive/callback")
async def google_drive_callback(
    request: OAuthCallbackRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    """Handle Google Drive OAuth callback."""
    import httpx

    async with httpx.AsyncClient() as client:
        # Exchange code for tokens
        response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": request.code,
                "grant_type": "authorization_code",
                "redirect_uri": f"{settings.GOOGLE_REDIRECT_URI.replace('/callback', '/drive/callback')}",
            },
        )

        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Failed to authenticate with Google Drive",
            )

        tokens = response.json()

    # Create or update integration
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.GOOGLE_DRIVE,
        )
    )
    integration = result.scalar_one_or_none()

    if integration:
        integration.access_token = tokens["access_token"]
        integration.refresh_token = tokens.get("refresh_token", integration.refresh_token)
        integration.mark_active()
    else:
        integration = Integration(
            user_id=current_user.id,
            type=IntegrationType.GOOGLE_DRIVE,
            name="Google Drive",
            status=IntegrationStatus.ACTIVE,
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            config_json={"watch_folders": []},
        )
        db.add(integration)

    await db.commit()
    await db.refresh(integration)

    return IntegrationResponse.model_validate(integration)


@router.get("/google-drive/folders")
async def list_drive_folders(
    db: DBSession,
    current_user: CurrentUser,
    folder_id: Annotated[str | None, Query()] = None,
):
    """List Google Drive folder contents."""
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.GOOGLE_DRIVE,
            Integration.status == IntegrationStatus.ACTIVE,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Google Drive integration not found or not active",
        )

    contents = await google_drive_service.list_folder_contents(
        integration, folder_id
    )

    return contents


@router.put("/google-drive/config")
async def update_drive_config(
    config: GoogleDriveConfig,
    db: DBSession,
    current_user: CurrentUser,
):
    """Update Google Drive integration configuration."""
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.GOOGLE_DRIVE,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Google Drive integration not found",
        )

    integration.config_json = config.model_dump()
    await db.commit()

    return {"message": "Configuration updated"}


# ============ Salesforce Routes ============

@router.get("/salesforce/auth-url")
async def get_salesforce_auth_url(
    current_user: CurrentUser,
):
    """Get Salesforce OAuth authorization URL."""
    state = secrets.token_urlsafe(32)

    params = {
        "response_type": "code",
        "client_id": settings.SALESFORCE_CLIENT_ID,
        "redirect_uri": settings.SALESFORCE_REDIRECT_URI,
        "state": state,
    }

    auth_url = "https://login.salesforce.com/services/oauth2/authorize?" + "&".join(
        f"{k}={v}" for k, v in params.items()
    )

    return {"auth_url": auth_url, "state": state}


@router.post("/salesforce/callback")
async def salesforce_callback(
    request: OAuthCallbackRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    """Handle Salesforce OAuth callback."""
    import httpx

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://login.salesforce.com/services/oauth2/token",
            data={
                "grant_type": "authorization_code",
                "client_id": settings.SALESFORCE_CLIENT_ID,
                "client_secret": settings.SALESFORCE_CLIENT_SECRET,
                "code": request.code,
                "redirect_uri": settings.SALESFORCE_REDIRECT_URI,
            },
        )

        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Failed to authenticate with Salesforce",
            )

        tokens = response.json()

    # Create or update integration
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.SALESFORCE,
        )
    )
    integration = result.scalar_one_or_none()

    config = {
        "instance_url": tokens.get("instance_url"),
        "object_type": "Task",
    }

    if integration:
        integration.access_token = tokens["access_token"]
        integration.refresh_token = tokens.get("refresh_token", integration.refresh_token)
        integration.config_json = {**integration.config_json, **config} if integration.config_json else config
        integration.mark_active()
    else:
        integration = Integration(
            user_id=current_user.id,
            type=IntegrationType.SALESFORCE,
            name="Salesforce",
            status=IntegrationStatus.ACTIVE,
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token"),
            config_json=config,
        )
        db.add(integration)

    await db.commit()
    await db.refresh(integration)

    return IntegrationResponse.model_validate(integration)


@router.post("/salesforce/test", response_model=IntegrationTestResponse)
async def test_salesforce_connection(
    db: DBSession,
    current_user: CurrentUser,
):
    """Test Salesforce connection."""
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.SALESFORCE,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salesforce integration not found",
        )

    test_result = await salesforce_service.test_connection(integration)

    return IntegrationTestResponse(
        success=test_result["success"],
        message="Connection successful" if test_result["success"] else test_result.get("error", "Connection failed"),
        details=test_result,
    )


@router.put("/salesforce/config")
async def update_salesforce_config(
    config: SalesforceConfig,
    db: DBSession,
    current_user: CurrentUser,
):
    """Update Salesforce integration configuration."""
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.SALESFORCE,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salesforce integration not found",
        )

    # Merge with existing config (preserve instance_url)
    current_config = integration.config_json or {}
    new_config = config.model_dump()
    new_config["instance_url"] = current_config.get("instance_url", new_config.get("instance_url"))

    integration.config_json = new_config
    await db.commit()

    return {"message": "Configuration updated"}


@router.post("/salesforce/search")
async def search_salesforce_records(
    search_term: str,
    db: DBSession,
    current_user: CurrentUser,
    object_types: Annotated[list[str] | None, Query()] = None,
):
    """Search for records in Salesforce."""
    result = await db.execute(
        select(Integration).where(
            Integration.user_id == current_user.id,
            Integration.type == IntegrationType.SALESFORCE,
            Integration.status == IntegrationStatus.ACTIVE,
        )
    )
    integration = result.scalar_one_or_none()

    if not integration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salesforce integration not found or not active",
        )

    records = await salesforce_service.search_records(
        integration, search_term, object_types
    )

    return {"records": records}
