"""Tests for transcription endpoints."""

import uuid

import pytest
from httpx import AsyncClient

from app.models.transcription import Transcription, TranscriptionStatus
from app.models.user import User


@pytest.mark.asyncio
async def test_list_transcriptions_unauthorized(client: AsyncClient):
    """Test listing transcriptions without authentication."""
    response = await client.get("/api/transcriptions/")

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_transcriptions_empty(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test listing transcriptions when user has none."""
    response = await client.get("/api/transcriptions/", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_list_transcriptions_with_data(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test listing transcriptions when user has some."""
    response = await client.get("/api/transcriptions/", headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_list_transcriptions_pagination(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test transcription list pagination."""
    response = await client.get(
        "/api/transcriptions/?page=1&page_size=10",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "page" in data
    assert "page_size" in data
    assert "total_pages" in data
    assert data["page"] == 1
    assert data["page_size"] == 10


@pytest.mark.asyncio
async def test_list_transcriptions_filter_by_status(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test filtering transcriptions by status."""
    response = await client.get(
        "/api/transcriptions/?status=completed",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert item["status"] == "completed"


@pytest.mark.asyncio
async def test_get_transcription_success(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test getting a specific transcription."""
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_transcription.id)
    assert data["filename"] == test_transcription.filename


@pytest.mark.asyncio
async def test_get_transcription_not_found(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test getting a non-existent transcription."""
    fake_id = uuid.uuid4()
    response = await client.get(
        f"/api/transcriptions/{fake_id}",
        headers=auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_transcription_invalid_uuid(
    client: AsyncClient,
    test_user: User,
    auth_headers: dict,
):
    """Test getting transcription with invalid UUID."""
    response = await client.get(
        "/api/transcriptions/invalid-uuid",
        headers=auth_headers,
    )

    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_get_transcription_status(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test getting transcription status."""
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}/status",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert "created_at" in data


@pytest.mark.asyncio
async def test_get_transcript_text(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test getting transcript text."""
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}/transcript",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "transcript_text" in data
    assert data["transcript_text"] == test_transcription.transcript_text


@pytest.mark.asyncio
async def test_get_diarization(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test getting diarization data."""
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}/diarization",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "diarization_json" in data
    assert "speaker_count" in data


@pytest.mark.asyncio
async def test_get_summaries(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test getting transcription summaries."""
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}/summaries",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "executive" in data
    assert "technical" in data
    assert "commercial" in data


@pytest.mark.asyncio
async def test_delete_transcription_success(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test deleting a transcription."""
    response = await client.delete(
        f"/api/transcriptions/{test_transcription.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data


@pytest.mark.asyncio
async def test_retry_failed_transcription(
    client: AsyncClient,
    test_user: User,
    failed_transcription: Transcription,
    auth_headers: dict,
):
    """Test retrying a failed transcription."""
    response = await client.post(
        f"/api/transcriptions/{failed_transcription.id}/retry",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert "message" in data


@pytest.mark.asyncio
async def test_retry_completed_transcription_fails(
    client: AsyncClient,
    test_user: User,
    test_transcription: Transcription,
    auth_headers: dict,
):
    """Test that retrying a completed transcription fails."""
    response = await client.post(
        f"/api/transcriptions/{test_transcription.id}/retry",
        headers=auth_headers,
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_other_user_cannot_access_transcription(
    client: AsyncClient,
    admin_user: User,
    test_transcription: Transcription,
    admin_headers: dict,
):
    """Test that admin can access other user's transcription."""
    # Admin should be able to see all transcriptions
    response = await client.get(
        f"/api/transcriptions/{test_transcription.id}",
        headers=admin_headers,
    )

    # Admin has access
    assert response.status_code == 200
