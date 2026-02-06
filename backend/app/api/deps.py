"""API dependencies for authentication and database."""

import uuid
from typing import Annotated, AsyncGenerator

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.user import AuthProvider, User, UserRole

# Create async engine
# Convert sync URL to async URL
async_database_url = settings.DATABASE_URL.replace(
    "postgresql://", "postgresql+asyncpg://"
)

engine = create_async_engine(
    async_database_url,
    echo=settings.DEBUG,
    future=True,
    pool_size=20,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600,
    pool_pre_ping=True,
)

# Session factory
async_session = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Default system user email
DEFAULT_USER_EMAIL = "system@xrecorder.app"


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to get database session."""
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


async def get_or_create_default_user(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Get or create a default system user for non-authenticated access."""
    result = await db.execute(
        select(User).where(User.email == DEFAULT_USER_EMAIL)
    )
    user = result.scalar_one_or_none()

    if not user:
        # Create default system user
        user = User(
            id=uuid.uuid4(),
            email=DEFAULT_USER_EMAIL,
            name="Sistema",
            role=UserRole.ADMIN,
            auth_provider=AuthProvider.LOCAL,
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    return user


# Type aliases for cleaner dependency injection
DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_or_create_default_user)]
AdminUser = Annotated[User, Depends(get_or_create_default_user)]
