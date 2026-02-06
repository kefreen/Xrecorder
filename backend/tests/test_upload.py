"""Tests for upload endpoints."""

import io
import pytest
from httpx import AsyncClient

from app.models.user import User


@pytest.mark.asyncio
async def test_get_supported_formats(client: AsyncClient):
    """Test getting supported file formats."""
    response = await client.get("/api/upload/supported-formats")

    assert response.status_code == 200
    data = response.json()
    assert "formats" in data
    assert "max_size_mb" in data
    assert "mp3" in data["formats"]
    assert "mp4" in data["formats"]


@pytest.mark.asyncio
async def test_upload_invalid_format(
    client: AsyncClient,
    system_user: User,
):
    """Test uploading file with invalid format."""
    files = {"file": ("test.txt", b"text content", "text/plain")}
    data = {"language": "pt-BR"}

    response = await client.post(
        "/api/upload/",
        files=files,
        data=data,
    )

    assert response.status_code == 400
    assert "not allowed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_upload_missing_file(
    client: AsyncClient,
    system_user: User,
):
    """Test upload endpoint without file."""
    response = await client.post("/api/upload/")

    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_upload_valid_mp3(
    client: AsyncClient,
    system_user: User,
    monkeypatch,
):
    """Test uploading a valid MP3 file."""
    # Mock the Celery task to avoid actual processing
    from app.workers import tasks
    monkeypatch.setattr(tasks.process_transcription, "delay", lambda x: None)

    # Create a fake audio file
    fake_audio = b"fake mp3 audio content" * 100
    files = {"file": ("test_audio.mp3", fake_audio, "audio/mpeg")}
    data = {"language": "pt-BR"}

    response = await client.post(
        "/api/upload/",
        files=files,
        data=data,
    )

    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["status"] == "pending"
    assert "message" in data


@pytest.mark.asyncio
async def test_upload_valid_mp4(
    client: AsyncClient,
    system_user: User,
    monkeypatch,
):
    """Test uploading a valid MP4 file."""
    # Mock the Celery task
    from app.workers import tasks
    monkeypatch.setattr(tasks.process_transcription, "delay", lambda x: None)

    fake_video = b"fake mp4 video content" * 100
    files = {"file": ("test_video.mp4", fake_video, "video/mp4")}
    data = {"language": "en-US"}

    response = await client.post(
        "/api/upload/",
        files=files,
        data=data,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == "test_video.mp4"


@pytest.mark.asyncio
async def test_upload_with_default_language(
    client: AsyncClient,
    system_user: User,
    monkeypatch,
):
    """Test upload uses default language when not specified."""
    from app.workers import tasks
    monkeypatch.setattr(tasks.process_transcription, "delay", lambda x: None)

    fake_audio = b"fake audio content" * 100
    files = {"file": ("test.mp3", fake_audio, "audio/mpeg")}

    response = await client.post(
        "/api/upload/",
        files=files,
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_upload_url_invalid_url(
    client: AsyncClient,
    system_user: User,
):
    """Test URL upload with invalid URL."""
    response = await client.post(
        "/api/upload/url",
        params={"url": "not-a-valid-url", "language": "pt-BR"},
    )

    assert response.status_code == 400
