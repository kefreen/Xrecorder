"""Admin routes for system management."""

from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import AdminUser, DBSession
from app.core.config import settings
from app.core.logging import get_logger
from app.models.user import User, UserRole
from app.models.transcription import Transcription, TranscriptionStatus
from app.models.integration import Integration, IntegrationStatus
from app.services.llm import LLMProviderFactory
from app.schemas.user import UserResponse, UserUpdate

logger = get_logger(__name__)

router = APIRouter(prefix="/admin", tags=["Admin"])


# ============ Dashboard & Metrics ============

@router.get("/dashboard")
async def get_admin_dashboard(
    db: DBSession,
    admin_user: AdminUser,
):
    """Get admin dashboard with system metrics."""
    # User stats
    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    admin_users = (await db.execute(
        select(func.count(User.id)).where(User.role == UserRole.ADMIN)
    )).scalar() or 0

    # Transcription stats
    total_transcriptions = (await db.execute(select(func.count(Transcription.id)))).scalar() or 0

    # Status breakdown
    status_counts = {}
    for status_value in TranscriptionStatus:
        count = (await db.execute(
            select(func.count(Transcription.id)).where(Transcription.status == status_value)
        )).scalar() or 0
        status_counts[status_value.value] = count

    # Total minutes transcribed
    total_seconds = (await db.execute(
        select(func.sum(Transcription.audio_duration_seconds)).where(
            Transcription.status == TranscriptionStatus.COMPLETED
        )
    )).scalar() or 0

    # Integration stats
    active_integrations = (await db.execute(
        select(func.count(Integration.id)).where(Integration.status == IntegrationStatus.ACTIVE)
    )).scalar() or 0

    # Recent activity (last 24 hours)
    yesterday = datetime.utcnow() - timedelta(days=1)
    recent_transcriptions = (await db.execute(
        select(func.count(Transcription.id)).where(Transcription.created_at > yesterday)
    )).scalar() or 0

    return {
        "users": {
            "total": total_users,
            "admins": admin_users,
        },
        "transcriptions": {
            "total": total_transcriptions,
            "by_status": status_counts,
            "total_minutes": total_seconds // 60,
            "last_24h": recent_transcriptions,
        },
        "integrations": {
            "active": active_integrations,
        },
        "system": {
            "llm_provider": settings.LLM_PROVIDER.value,
            "version": settings.APP_VERSION,
        },
    }


@router.get("/metrics")
async def get_system_metrics(
    db: DBSession,
    admin_user: AdminUser,
    days: Annotated[int, Query(ge=1, le=90)] = 30,
):
    """Get system metrics over time."""
    start_date = datetime.utcnow() - timedelta(days=days)

    # Daily transcription counts
    daily_stats = []
    for i in range(days):
        date = start_date + timedelta(days=i)
        next_date = date + timedelta(days=1)

        count = (await db.execute(
            select(func.count(Transcription.id)).where(
                Transcription.created_at >= date,
                Transcription.created_at < next_date,
            )
        )).scalar() or 0

        completed = (await db.execute(
            select(func.count(Transcription.id)).where(
                Transcription.processed_at >= date,
                Transcription.processed_at < next_date,
            )
        )).scalar() or 0

        daily_stats.append({
            "date": date.strftime("%Y-%m-%d"),
            "uploads": count,
            "completed": completed,
        })

    # LLM provider usage
    llm_usage = {}
    result = await db.execute(
        select(
            Transcription.llm_provider,
            func.count(Transcription.id),
        ).where(
            Transcription.llm_provider.isnot(None)
        ).group_by(Transcription.llm_provider)
    )
    for provider, count in result.all():
        llm_usage[provider] = count

    # Average processing time (rough estimate)
    avg_duration = (await db.execute(
        select(func.avg(Transcription.audio_duration_seconds)).where(
            Transcription.status == TranscriptionStatus.COMPLETED
        )
    )).scalar() or 0

    return {
        "period_days": days,
        "daily_stats": daily_stats,
        "llm_usage": llm_usage,
        "average_audio_duration_seconds": round(avg_duration, 1),
    }


# ============ User Management ============

@router.get("/users")
async def list_users(
    db: DBSession,
    admin_user: AdminUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """List all users (admin only)."""
    # Get total count
    total = (await db.execute(select(func.count(User.id)))).scalar() or 0

    # Get users
    result = await db.execute(
        select(User)
        .order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    users = result.scalars().all()

    return {
        "items": [UserResponse.model_validate(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.put("/users/{user_id}")
async def update_user(
    user_id: UUID,
    update: UserUpdate,
    db: DBSession,
    admin_user: AdminUser,
):
    """Update a user (admin only)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Update fields
    if update.name is not None:
        user.name = update.name
    if update.role is not None:
        user.role = update.role

    await db.commit()
    await db.refresh(user)

    return UserResponse.model_validate(user)


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: UUID,
    db: DBSession,
    admin_user: AdminUser,
):
    """Delete a user (admin only)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if str(user.id) == str(admin_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete yourself",
        )

    await db.delete(user)
    await db.commit()

    return {"message": "User deleted successfully"}


# ============ Health & Configuration ============

@router.get("/health")
async def health_check(
    db: DBSession,
    admin_user: AdminUser,
):
    """Get system health status."""
    health = {
        "status": "healthy",
        "components": {},
        "timestamp": datetime.utcnow().isoformat(),
    }

    # Database check
    try:
        await db.execute(select(func.count(User.id)))
        health["components"]["database"] = {"status": "healthy"}
    except Exception as e:
        health["components"]["database"] = {"status": "unhealthy", "error": str(e)}
        health["status"] = "degraded"

    # Redis check (via Celery)
    try:
        from app.workers.celery_app import celery_app
        celery_app.control.ping(timeout=1)
        health["components"]["redis"] = {"status": "healthy"}
    except Exception as e:
        health["components"]["redis"] = {"status": "unhealthy", "error": str(e)}
        health["status"] = "degraded"

    # LLM providers check
    llm_health = await LLMProviderFactory.health_check_all()
    health["components"]["llm_providers"] = {
        provider: {"status": "healthy" if available else "unavailable"}
        for provider, available in llm_health.items()
    }

    return health


@router.get("/config")
async def get_config(
    admin_user: AdminUser,
):
    """Get current configuration (admin only)."""
    return {
        "app_name": settings.APP_NAME,
        "app_version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        "llm_provider": settings.LLM_PROVIDER.value,
        "ollama_model": settings.OLLAMA_MODEL,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "allowed_extensions": settings.ALLOWED_EXTENSIONS,
        "cors_origins": settings.cors_origins_list,
        # Don't expose secrets
        "google_configured": bool(settings.GOOGLE_CLIENT_ID),
        "salesforce_configured": bool(settings.SALESFORCE_CLIENT_ID),
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "openai_configured": bool(settings.OPENAI_API_KEY),
        "anthropic_configured": bool(settings.ANTHROPIC_API_KEY),
    }


@router.get("/llm-providers")
async def get_llm_providers(
    admin_user: AdminUser,
):
    """Get available LLM providers and their status."""
    providers = LLMProviderFactory.list_providers()
    health = await LLMProviderFactory.health_check_all()

    result = []
    for provider in providers:
        result.append({
            "name": provider,
            "available": health.get(provider, False),
            "is_default": provider == settings.LLM_PROVIDER.value,
        })

    return {
        "providers": result,
        "default": settings.LLM_PROVIDER.value,
    }


# ============ Failed Transcriptions ============

@router.get("/failed-transcriptions")
async def list_failed_transcriptions(
    db: DBSession,
    admin_user: AdminUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """List all failed transcriptions."""
    query = select(Transcription).where(
        Transcription.status == TranscriptionStatus.FAILED
    ).order_by(Transcription.updated_at.desc())

    total = (await db.execute(
        select(func.count()).select_from(query.subquery())
    )).scalar() or 0

    result = await db.execute(
        query.offset((page - 1) * page_size).limit(page_size)
    )
    transcriptions = result.scalars().all()

    return {
        "items": [
            {
                "id": t.id,
                "filename": t.original_filename,
                "user_id": t.user_id,
                "error_message": t.error_message,
                "retry_count": t.retry_count,
                "can_retry": t.can_retry,
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            }
            for t in transcriptions
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/failed-transcriptions/{transcription_id}/retry")
async def admin_retry_transcription(
    transcription_id: UUID,
    db: DBSession,
    admin_user: AdminUser,
):
    """Retry a failed transcription (admin override, ignores retry limit)."""
    from app.workers.tasks import process_transcription

    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Reset status (admin can retry even if max retries exceeded)
    transcription.status = TranscriptionStatus.PENDING
    transcription.error_message = None
    transcription.retry_count = 0  # Reset retry count for admin
    await db.commit()

    # Queue for processing
    process_transcription.delay(transcription_id)

    return {"message": "Transcription queued for retry", "id": transcription_id}
