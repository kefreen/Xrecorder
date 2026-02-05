"""Google Drive integration service."""

import io
from datetime import datetime, timezone
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from app.core.config import settings
from app.core.logging import get_logger
from app.models.integration import Integration

logger = get_logger(__name__)


class GoogleDriveService:
    """Service for Google Drive integration."""

    SCOPES = [
        "https://www.googleapis.com/auth/drive.readonly",
        "https://www.googleapis.com/auth/drive.file",
    ]

    SUPPORTED_MIME_TYPES = [
        "audio/mpeg",
        "audio/mp3",
        "audio/wav",
        "audio/x-wav",
        "audio/mp4",
        "audio/m4a",
        "video/mp4",
        "video/webm",
        "audio/webm",
        "audio/ogg",
    ]

    def _get_service(self, integration: Integration):
        """Get Google Drive API service."""
        if not integration.access_token:
            raise ValueError("No access token available for integration")

        credentials = Credentials(
            token=integration.access_token,
            refresh_token=integration.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.GOOGLE_CLIENT_ID,
            client_secret=settings.GOOGLE_CLIENT_SECRET,
        )

        return build("drive", "v3", credentials=credentials)

    async def list_folder_contents(
        self,
        integration: Integration,
        folder_id: str | None = None,
        page_size: int = 100,
    ) -> dict[str, Any]:
        """List contents of a Google Drive folder.

        Args:
            integration: Integration instance with credentials.
            folder_id: Folder ID to list. Defaults to root.
            page_size: Number of items per page.

        Returns:
            Dictionary with folder contents.
        """
        try:
            service = self._get_service(integration)

            # Build query
            query_parts = []

            if folder_id:
                query_parts.append(f"'{folder_id}' in parents")
            else:
                query_parts.append("'root' in parents")

            query_parts.append("trashed = false")

            query = " and ".join(query_parts)

            # Execute request
            results = service.files().list(
                q=query,
                pageSize=page_size,
                fields="nextPageToken, files(id, name, mimeType, size, createdTime, modifiedTime, webViewLink)",
            ).execute()

            files = results.get("files", [])

            # Filter for supported file types
            audio_video_files = [
                f for f in files
                if f.get("mimeType") in self.SUPPORTED_MIME_TYPES
            ]

            folders = [
                f for f in files
                if f.get("mimeType") == "application/vnd.google-apps.folder"
            ]

            return {
                "folder_id": folder_id or "root",
                "files": [
                    {
                        "id": f["id"],
                        "name": f["name"],
                        "mime_type": f.get("mimeType"),
                        "size": int(f.get("size", 0)),
                        "created_time": f.get("createdTime"),
                        "modified_time": f.get("modifiedTime"),
                        "web_view_link": f.get("webViewLink"),
                    }
                    for f in audio_video_files
                ],
                "folders": [
                    {
                        "id": f["id"],
                        "name": f["name"],
                    }
                    for f in folders
                ],
                "total_files": len(audio_video_files),
                "total_folders": len(folders),
            }

        except Exception as e:
            logger.error("drive_list_failed", error=str(e), folder_id=folder_id)
            raise

    async def download_file(
        self,
        integration: Integration,
        file_id: str,
        destination_path: str,
    ) -> dict[str, Any]:
        """Download a file from Google Drive.

        Args:
            integration: Integration instance with credentials.
            file_id: File ID to download.
            destination_path: Local path to save the file.

        Returns:
            Download result metadata.
        """
        try:
            service = self._get_service(integration)

            # Get file metadata
            file_metadata = service.files().get(
                fileId=file_id,
                fields="id, name, mimeType, size",
            ).execute()

            # Download file
            request = service.files().get_media(fileId=file_id)

            with open(destination_path, "wb") as fh:
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                while not done:
                    _, done = downloader.next_chunk()

            logger.info(
                "file_downloaded",
                file_id=file_id,
                name=file_metadata.get("name"),
                size=file_metadata.get("size"),
            )

            return {
                "id": file_id,
                "name": file_metadata.get("name"),
                "mime_type": file_metadata.get("mimeType"),
                "size": int(file_metadata.get("size", 0)),
                "destination_path": destination_path,
            }

        except Exception as e:
            logger.error("drive_download_failed", error=str(e), file_id=file_id)
            raise

    async def watch_folder(
        self,
        integration: Integration,
        folder_id: str,
    ) -> dict[str, Any]:
        """Set up a watch on a folder for new files.

        Note: This requires a webhook endpoint to receive notifications.

        Args:
            integration: Integration instance with credentials.
            folder_id: Folder ID to watch.

        Returns:
            Watch channel information.
        """
        try:
            service = self._get_service(integration)

            # Create watch channel
            # Note: This requires a public webhook URL
            channel_id = f"xrecorder-{folder_id}-{datetime.now(timezone.utc).timestamp()}"

            watch_request = {
                "id": channel_id,
                "type": "web_hook",
                "address": f"{settings.GOOGLE_REDIRECT_URI.replace('/callback', '/drive-webhook')}",
            }

            result = service.files().watch(
                fileId=folder_id,
                body=watch_request,
            ).execute()

            return {
                "channel_id": result.get("id"),
                "resource_id": result.get("resourceId"),
                "expiration": result.get("expiration"),
            }

        except Exception as e:
            logger.error("drive_watch_failed", error=str(e), folder_id=folder_id)
            raise

    async def get_new_files_since(
        self,
        integration: Integration,
        folder_id: str,
        since: datetime,
    ) -> list[dict[str, Any]]:
        """Get new files in a folder since a specific time.

        Args:
            integration: Integration instance with credentials.
            folder_id: Folder ID to check.
            since: Datetime to check from.

        Returns:
            List of new files.
        """
        try:
            service = self._get_service(integration)

            # Format datetime for Google API
            since_str = since.strftime("%Y-%m-%dT%H:%M:%S")

            query = f"'{folder_id}' in parents and trashed = false and modifiedTime > '{since_str}'"

            results = service.files().list(
                q=query,
                pageSize=100,
                fields="files(id, name, mimeType, size, createdTime, modifiedTime)",
            ).execute()

            files = results.get("files", [])

            # Filter for supported file types
            new_files = [
                {
                    "id": f["id"],
                    "name": f["name"],
                    "mime_type": f.get("mimeType"),
                    "size": int(f.get("size", 0)),
                    "created_time": f.get("createdTime"),
                    "modified_time": f.get("modifiedTime"),
                }
                for f in files
                if f.get("mimeType") in self.SUPPORTED_MIME_TYPES
            ]

            return new_files

        except Exception as e:
            logger.error("drive_get_new_files_failed", error=str(e), folder_id=folder_id)
            raise

    def sync(self, integration: Integration) -> dict[str, Any]:
        """Sync integration - check for new files in watched folders.

        Args:
            integration: Integration instance.

        Returns:
            Sync result.
        """
        import asyncio

        config = integration.config_json or {}
        watch_folders = config.get("watch_folders", [])

        if not watch_folders:
            return {"status": "no_folders_configured", "new_files": 0}

        since = integration.last_sync_at or datetime.now(timezone.utc)
        total_new_files = 0

        for folder_id in watch_folders:
            try:
                new_files = asyncio.run(
                    self.get_new_files_since(integration, folder_id, since)
                )
                total_new_files += len(new_files)

                # TODO: Queue files for processing
                for file in new_files:
                    logger.info(
                        "new_drive_file_found",
                        file_id=file["id"],
                        name=file["name"],
                    )

            except Exception as e:
                logger.error(
                    "folder_sync_failed",
                    folder_id=folder_id,
                    error=str(e),
                )

        return {
            "status": "success",
            "new_files": total_new_files,
            "folders_synced": len(watch_folders),
        }


# Singleton instance
google_drive_service = GoogleDriveService()
