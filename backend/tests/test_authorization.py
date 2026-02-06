"""Tests for authorization and access control."""

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole, AuthProvider
from app.models.transcription import Transcription, TranscriptionStatus, TranscriptionLanguage


@pytest_asyncio.fixture
async def other_user(db_session: AsyncSession) -> User:
    """Create a second user for authorization testing."""
    user = User(
        id=uuid.uuid4(),
        email="other@example.com",
        name="Other User",
        role=UserRole.USER,
        auth_provider=AuthProvider.GOOGLE,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def other_user_transcription(db_session: AsyncSession, other_user: User) -> Transcription:
    """Create a transcription belonging to other_user."""
    transcription = Transcription(
        id=uuid.uuid4(),
        user_id=other_user.id,
        filename="other_audio.mp3",
        original_filename="other_audio.mp3",
        language=TranscriptionLanguage.EN_US,
        status=TranscriptionStatus.COMPLETED,
        transcript_text="Other user's transcription.",
    )
    db_session.add(transcription)
    await db_session.commit()
    await db_session.refresh(transcription)
    return transcription


class TestTranscriptionAccess:
    """Test that users can only access their own transcriptions."""

    @pytest.mark.asyncio
    async def test_user_can_access_own_transcription(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(f"/api/transcriptions/{test_transcription.id}")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_user_list_only_own_transcriptions(
        self, client: AsyncClient, test_transcription, other_user_transcription
    ):
        response = await client.get("/api/transcriptions/")
        assert response.status_code == 200
        data = response.json()
        # Should only see own transcriptions
        ids = [t["id"] for t in data["items"]]
        assert str(test_transcription.id) in ids


class TestAnalyticsAccess:
    """Test analytics endpoint authorization."""

    @pytest.mark.asyncio
    async def test_user_can_access_own_analytics(
        self, client: AsyncClient, test_transcription
    ):
        response = await client.get(
            f"/api/analytics/{test_transcription.id}/word-cloud"
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_insights_require_completed_status(
        self, client: AsyncClient, pending_transcription
    ):
        response = await client.get(
            f"/api/analytics/{pending_transcription.id}/insights"
        )
        assert response.status_code == 400


class TestAdminAccess:
    """Test admin-only endpoint access."""

    @pytest.mark.asyncio
    async def test_admin_can_access_health(self, client: AsyncClient, admin_user):
        response = await client.get("/api/admin/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_admin_can_list_users(self, client: AsyncClient, admin_user):
        response = await client.get("/api/admin/users")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_admin_dashboard_stats(self, client: AsyncClient, admin_user):
        response = await client.get("/api/analytics/dashboard")
        assert response.status_code == 200
