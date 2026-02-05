"""Salesforce integration service."""

from datetime import datetime
from typing import Any

from simple_salesforce import Salesforce, SalesforceAuthenticationFailed

from app.core.config import settings
from app.core.logging import get_logger
from app.models.integration import Integration
from app.models.transcription import Transcription

logger = get_logger(__name__)


class SalesforceService:
    """Service for Salesforce integration."""

    def _get_client(self, integration: Integration) -> Salesforce:
        """Get Salesforce API client."""
        if not integration.access_token:
            raise ValueError("No access token available for integration")

        config = integration.config_json or {}
        instance_url = config.get("instance_url", "")

        if not instance_url:
            raise ValueError("No Salesforce instance URL configured")

        return Salesforce(
            instance_url=instance_url,
            session_id=integration.access_token,
        )

    async def create_task(
        self,
        integration: Integration,
        subject: str,
        description: str,
        related_to_id: str | None = None,
        status: str = "Not Started",
        priority: str = "Normal",
    ) -> dict[str, Any]:
        """Create a Task in Salesforce.

        Args:
            integration: Integration instance with credentials.
            subject: Task subject.
            description: Task description.
            related_to_id: Related record ID (WhatId).
            status: Task status.
            priority: Task priority.

        Returns:
            Created task information.
        """
        try:
            sf = self._get_client(integration)

            task_data = {
                "Subject": subject,
                "Description": description,
                "Status": status,
                "Priority": priority,
            }

            if related_to_id:
                task_data["WhatId"] = related_to_id

            config = integration.config_json or {}
            if config.get("default_owner_id"):
                task_data["OwnerId"] = config["default_owner_id"]

            result = sf.Task.create(task_data)

            logger.info(
                "salesforce_task_created",
                task_id=result.get("id"),
                subject=subject,
            )

            return {
                "success": result.get("success", False),
                "id": result.get("id"),
                "errors": result.get("errors", []),
            }

        except SalesforceAuthenticationFailed as e:
            logger.error("salesforce_auth_failed", error=str(e))
            raise ValueError("Salesforce authentication failed. Please re-authenticate.") from e
        except Exception as e:
            logger.error("salesforce_task_create_failed", error=str(e))
            raise

    async def create_note(
        self,
        integration: Integration,
        title: str,
        body: str,
        parent_id: str,
    ) -> dict[str, Any]:
        """Create a Note in Salesforce.

        Args:
            integration: Integration instance with credentials.
            title: Note title.
            body: Note body/content.
            parent_id: Parent record ID.

        Returns:
            Created note information.
        """
        try:
            sf = self._get_client(integration)

            # Use ContentNote for enhanced notes
            note_data = {
                "Title": title,
                "Content": body,  # Note: ContentNote uses base64 encoded content
            }

            # Create ContentNote
            result = sf.ContentNote.create(note_data)

            if result.get("success"):
                # Link note to parent record
                link_data = {
                    "ContentDocumentId": result["id"],
                    "LinkedEntityId": parent_id,
                    "ShareType": "V",  # Viewer access
                }
                sf.ContentDocumentLink.create(link_data)

            logger.info(
                "salesforce_note_created",
                note_id=result.get("id"),
                parent_id=parent_id,
            )

            return {
                "success": result.get("success", False),
                "id": result.get("id"),
                "errors": result.get("errors", []),
            }

        except SalesforceAuthenticationFailed as e:
            logger.error("salesforce_auth_failed", error=str(e))
            raise ValueError("Salesforce authentication failed. Please re-authenticate.") from e
        except Exception as e:
            logger.error("salesforce_note_create_failed", error=str(e))
            raise

    async def create_transcription_record(
        self,
        integration: Integration,
        transcription: Transcription,
        related_to_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a Task/Note in Salesforce from a transcription.

        Args:
            integration: Integration instance with credentials.
            transcription: Transcription with analysis data.
            related_to_id: Optional related record ID.

        Returns:
            Created record information.
        """
        config = integration.config_json or {}
        object_type = config.get("object_type", "Task")

        # Build description from transcription
        description_parts = []

        if transcription.summary_executive:
            description_parts.append("=== RESUMO EXECUTIVO ===")
            description_parts.append(transcription.summary_executive)
            description_parts.append("")

        if transcription.summary_commercial:
            description_parts.append("=== RESUMO COMERCIAL ===")
            description_parts.append(transcription.summary_commercial)
            description_parts.append("")

        if transcription.entities_json:
            entities = transcription.entities_json
            if entities.get("names"):
                description_parts.append(f"Participantes: {', '.join(entities['names'][:5])}")
            if entities.get("values"):
                description_parts.append(f"Valores mencionados: {', '.join(entities['values'][:5])}")
            if entities.get("dates"):
                description_parts.append(f"Datas: {', '.join(entities['dates'][:5])}")

        description = "\n".join(description_parts)

        # Create subject
        subject = f"Transcrição: {transcription.original_filename}"

        if object_type == "Note":
            return await self.create_note(
                integration=integration,
                title=subject,
                body=description,
                parent_id=related_to_id or config.get("default_parent_id", ""),
            )
        else:
            return await self.create_task(
                integration=integration,
                subject=subject,
                description=description,
                related_to_id=related_to_id,
            )

    async def search_records(
        self,
        integration: Integration,
        search_term: str,
        object_types: list[str] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Search for records in Salesforce.

        Args:
            integration: Integration instance with credentials.
            search_term: Search term.
            object_types: List of object types to search.
            limit: Maximum results.

        Returns:
            List of matching records.
        """
        try:
            sf = self._get_client(integration)

            if object_types is None:
                object_types = ["Account", "Contact", "Opportunity", "Lead"]

            # Build SOSL query
            search_query = f"FIND {{{search_term}}} IN ALL FIELDS RETURNING "
            search_query += ", ".join([
                f"{obj}(Id, Name)" for obj in object_types
            ])
            search_query += f" LIMIT {limit}"

            result = sf.search(search_query)

            records = []
            for search_record in result.get("searchRecords", []):
                records.append({
                    "id": search_record["Id"],
                    "name": search_record.get("Name", ""),
                    "type": search_record["attributes"]["type"],
                })

            return records

        except Exception as e:
            logger.error("salesforce_search_failed", error=str(e))
            raise

    async def test_connection(self, integration: Integration) -> dict[str, Any]:
        """Test Salesforce connection.

        Args:
            integration: Integration instance with credentials.

        Returns:
            Connection test result.
        """
        try:
            sf = self._get_client(integration)

            # Get org info
            org_info = sf.query("SELECT Id, Name FROM Organization LIMIT 1")

            return {
                "success": True,
                "organization": org_info["records"][0] if org_info["records"] else None,
            }

        except SalesforceAuthenticationFailed:
            return {
                "success": False,
                "error": "Authentication failed",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }

    def sync(self, integration: Integration) -> dict[str, Any]:
        """Sync integration - process pending transcriptions.

        Args:
            integration: Integration instance.

        Returns:
            Sync result.
        """
        # This is called by the Celery task
        # For Salesforce, we might want to retry failed uploads
        # or sync any pending transcriptions

        config = integration.config_json or {}
        auto_sync = config.get("auto_sync", False)

        if not auto_sync:
            return {"status": "auto_sync_disabled"}

        return {
            "status": "success",
            "synced": 0,  # TODO: Implement pending sync
        }


# Singleton instance
salesforce_service = SalesforceService()
