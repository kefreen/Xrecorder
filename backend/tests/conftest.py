"""Test configuration and fixtures."""

import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine, event, String
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from app.core.config import settings
from app.core.security import create_access_token
from app.models.base import Base
from app.models.user import AuthProvider, User, UserRole
from app.models.transcription import Transcription, TranscriptionStatus, TranscriptionLanguage
from app.api.deps import get_db
from app.main import app

# Use PostgreSQL for tests (same as production) via test container
# For local testing without containers, fallback to SQLite with String UUIDs
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://xrecorder:xrecorder_secret@postgres:5432/xrecorder_test"
)


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def async_engine():
    """Create async test database engine."""
    # Use PostgreSQL for proper UUID support
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(async_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create async database session for tests."""
    async_session = sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        name="Test User",
        google_id="google_test_123",
        role=UserRole.USER,
        auth_provider=AuthProvider.GOOGLE,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture(scope="function")
async def admin_user(db_session: AsyncSession) -> User:
    """Create an admin test user."""
    user = User(
        id=uuid.uuid4(),
        email="admin@example.com",
        name="Admin User",
        google_id="google_admin_123",
        role=UserRole.ADMIN,
        auth_provider=AuthProvider.GOOGLE,
        is_active=True,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def user_token(test_user: User) -> str:
    """Generate JWT token for test user."""
    token_data = {
        "sub": str(test_user.id),
        "email": test_user.email,
        "name": test_user.name,
        "role": test_user.role.value,
    }
    return create_access_token(data=token_data)


@pytest.fixture
def admin_token(admin_user: User) -> str:
    """Generate JWT token for admin user."""
    token_data = {
        "sub": str(admin_user.id),
        "email": admin_user.email,
        "name": admin_user.name,
        "role": admin_user.role.value,
    }
    return create_access_token(data=token_data)


@pytest.fixture
def auth_headers(user_token: str) -> dict:
    """Get authorization headers for test user."""
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture
def admin_headers(admin_token: str) -> dict:
    """Get authorization headers for admin user."""
    return {"Authorization": f"Bearer {admin_token}"}


@pytest_asyncio.fixture(scope="function")
async def test_transcription(db_session: AsyncSession, test_user: User) -> Transcription:
    """Create a test transcription."""
    transcription = Transcription(
        id=uuid.uuid4(),
        user_id=test_user.id,
        filename="test_audio.mp3",
        original_filename="test_audio.mp3",
        file_path="/tmp/test_audio.mp3",
        file_size_bytes=1024000,
        mime_type="audio/mpeg",
        language=TranscriptionLanguage.PT_BR,
        status=TranscriptionStatus.COMPLETED,
        transcript_text="This is a test transcription.",
        transcript_json={"words": []},
        diarization_json={"speakers": {}},
        speaker_count=2,
        audio_duration_seconds=120,
        sentiment_json={"overall_sentiment": 0.5, "sentiment_distribution": {}},
        entities_json={"names": ["John"], "dates": [], "values": []},
        word_frequency_json={"test": 5, "transcription": 3},
        summary_executive="Executive summary test",
        summary_technical="Technical summary test",
        summary_commercial="Commercial summary test",
        processed_at=datetime.utcnow(),  # Use naive datetime to match DB
    )
    db_session.add(transcription)
    await db_session.commit()
    await db_session.refresh(transcription)
    return transcription


@pytest_asyncio.fixture(scope="function")
async def pending_transcription(db_session: AsyncSession, test_user: User) -> Transcription:
    """Create a pending test transcription."""
    transcription = Transcription(
        id=uuid.uuid4(),
        user_id=test_user.id,
        filename="pending_audio.mp3",
        original_filename="pending_audio.mp3",
        language=TranscriptionLanguage.EN_US,
        status=TranscriptionStatus.PENDING,
    )
    db_session.add(transcription)
    await db_session.commit()
    await db_session.refresh(transcription)
    return transcription


@pytest_asyncio.fixture(scope="function")
async def failed_transcription(db_session: AsyncSession, test_user: User) -> Transcription:
    """Create a failed test transcription."""
    transcription = Transcription(
        id=uuid.uuid4(),
        user_id=test_user.id,
        filename="failed_audio.mp3",
        original_filename="failed_audio.mp3",
        language=TranscriptionLanguage.PT_BR,
        status=TranscriptionStatus.FAILED,
        error_message="Test error message",
        retry_count=1,
    )
    db_session.add(transcription)
    await db_session.commit()
    await db_session.refresh(transcription)
    return transcription


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create async test client with database override."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def sync_client(db_session: AsyncSession) -> Generator[TestClient, None, None]:
    """Create sync test client."""

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# Mock settings for tests
@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):
    """Mock settings for tests."""
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars")
