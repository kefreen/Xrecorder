"""Tests for analytics endpoints."""

import uuid

import pytest
from httpx import AsyncClient

from app.models.transcription import Transcription
from app.models.user import User


@pytest.mark.asyncio
async def test_get_word_cloud_data(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting word cloud data."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/word-cloud")

    assert response.status_code == 200
    data = response.json()
    assert "words" in data
    assert "total_unique_words" in data
    assert isinstance(data["words"], list)


@pytest.mark.asyncio
async def test_get_word_cloud_with_limit(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting word cloud data with custom limit."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/word-cloud?max_words=50")

    assert response.status_code == 200
    data = response.json()
    assert len(data["words"]) <= 50


@pytest.mark.asyncio
async def test_get_sentiment_chart_data(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting sentiment chart data."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/sentiment-chart")

    assert response.status_code == 200
    data = response.json()
    assert "overall_sentiment" in data
    assert "sentiment_label" in data
    assert data["sentiment_label"] in ["positive", "negative", "neutral"]


@pytest.mark.asyncio
async def test_get_engagement_dashboard_data(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting engagement dashboard data."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/engagement")

    assert response.status_code == 200
    data = response.json()
    assert "speaker_count" in data
    assert "duration_seconds" in data


@pytest.mark.asyncio
async def test_get_entities_data(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting entities data."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/entities")

    assert response.status_code == 200
    data = response.json()
    assert "entities" in data
    assert "total_entities" in data


@pytest.mark.asyncio
async def test_get_dashboard_stats(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting dashboard statistics."""
    response = await client.get("/api/analytics/dashboard")

    assert response.status_code == 200
    data = response.json()
    assert "total_transcriptions" in data
    assert "status_breakdown" in data
    assert "total_minutes_transcribed" in data
    assert "recent_transcriptions" in data


@pytest.mark.asyncio
async def test_get_all_insights(
    client: AsyncClient,
    test_transcription: Transcription,
):
    """Test getting all insights for a transcription."""
    response = await client.get(f"/api/analytics/{test_transcription.id}/insights")

    assert response.status_code == 200
    data = response.json()
    assert "summaries" in data
    assert "sentiment" in data
    assert "entities" in data
    assert "word_frequency" in data


@pytest.mark.asyncio
async def test_get_insights_pending_transcription(
    client: AsyncClient,
    pending_transcription: Transcription,
):
    """Test that insights are not available for pending transcriptions."""
    response = await client.get(f"/api/analytics/{pending_transcription.id}/insights")

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_analytics_not_found(
    client: AsyncClient,
    system_user: User,
):
    """Test analytics for non-existent transcription."""
    fake_id = uuid.uuid4()
    response = await client.get(f"/api/analytics/{fake_id}/word-cloud")

    assert response.status_code == 404
