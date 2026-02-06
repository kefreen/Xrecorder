"""Tests for API response schema validation."""

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.transcription import TranscriptionResponse
from app.schemas.integration import IntegrationResponse


class TestTranscriptionSchemaValidation:
    """Validate transcription API responses match Pydantic schemas."""

    @pytest.mark.asyncio
    async def test_get_transcription_matches_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(f"/api/transcriptions/{test_transcription.id}")
        assert response.status_code == 200
        data = response.json()

        # Validate all expected fields are present
        assert "id" in data
        assert "status" in data
        assert "filename" in data or "original_filename" in data

    @pytest.mark.asyncio
    async def test_list_transcriptions_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get("/api/transcriptions/")
        assert response.status_code == 200
        data = response.json()

        assert "items" in data
        assert "total" in data
        assert isinstance(data["items"], list)
        assert isinstance(data["total"], int)


class TestAnalyticsSchemaValidation:
    """Validate analytics API responses."""

    @pytest.mark.asyncio
    async def test_word_cloud_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/word-cloud"
        )
        assert response.status_code == 200
        data = response.json()

        assert "words" in data
        assert "total_unique_words" in data
        assert isinstance(data["words"], list)
        if data["words"]:
            word = data["words"][0]
            assert "text" in word
            assert "value" in word
            assert "size" in word

    @pytest.mark.asyncio
    async def test_sentiment_chart_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/sentiment-chart"
        )
        assert response.status_code == 200
        data = response.json()

        assert "timeline" in data
        assert "overall_sentiment" in data
        assert "sentiment_label" in data
        assert "distribution" in data

    @pytest.mark.asyncio
    async def test_engagement_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/engagement"
        )
        assert response.status_code == 200
        data = response.json()

        assert "speaker_count" in data
        assert "duration_seconds" in data
        assert "speaking_time" in data
        assert "talk_ratio" in data

    @pytest.mark.asyncio
    async def test_entities_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/entities"
        )
        assert response.status_code == 200
        data = response.json()

        assert "entities" in data
        assert "total_entities" in data
        assert "by_type" in data

    @pytest.mark.asyncio
    async def test_insights_schema(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/insights"
        )
        assert response.status_code == 200
        data = response.json()

        assert "id" in data
        assert "filename" in data
        assert "summaries" in data
        assert "sentiment" in data
        assert "entities" in data
        assert "word_frequency" in data
        # Validate summaries structure
        assert "executive" in data["summaries"]
        assert "technical" in data["summaries"]
        assert "commercial" in data["summaries"]

    @pytest.mark.asyncio
    async def test_dashboard_schema(
        self, client: AsyncClient, test_user
    ):
        response = await client.get("/api/analytics/dashboard")
        assert response.status_code == 200
        data = response.json()

        assert "total_transcriptions" in data
        assert "status_breakdown" in data
        assert "total_minutes_transcribed" in data
        assert "recent_transcriptions" in data
        assert isinstance(data["recent_transcriptions"], list)
