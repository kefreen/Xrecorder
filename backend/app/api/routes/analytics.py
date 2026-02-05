"""Analytics routes for insights and visualizations."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DBSession
from app.core.logging import get_logger
from app.models.transcription import Transcription, TranscriptionStatus
from app.models.user import UserRole
from app.services.sentiment import sentiment_service
from app.services.diarization import diarization_service

logger = get_logger(__name__)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/{transcription_id}/word-cloud")
async def get_word_cloud_data(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    max_words: Annotated[int, Query(ge=10, le=200)] = 100,
):
    """Get word frequency data for word cloud visualization."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    if not transcription.word_frequency_json:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Word frequency data not available",
        )

    # Sort and limit words
    word_freq = transcription.word_frequency_json
    sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:max_words]

    # Format for visualization
    words = [
        {"text": word, "value": count, "size": min(100, max(12, count * 2))}
        for word, count in sorted_words
    ]

    return {
        "words": words,
        "total_unique_words": len(word_freq),
        "top_word": sorted_words[0] if sorted_words else None,
    }


@router.get("/{transcription_id}/sentiment-chart")
async def get_sentiment_chart_data(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    interval_seconds: Annotated[float, Query(ge=10, le=300)] = 60,
):
    """Get sentiment timeline data for chart visualization."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    if not transcription.sentiment_json:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sentiment data not available",
        )

    # Generate timeline
    timeline = sentiment_service.generate_sentiment_timeline(
        transcription.sentiment_json,
        interval_seconds=interval_seconds,
    )

    # Get overall stats
    sentiment_data = transcription.sentiment_json
    overall_sentiment = sentiment_data.get("overall_sentiment", 0)
    distribution = sentiment_data.get("sentiment_distribution", {})

    return {
        "timeline": timeline,
        "overall_sentiment": overall_sentiment,
        "sentiment_label": (
            "positive" if overall_sentiment > 0.2
            else "negative" if overall_sentiment < -0.2
            else "neutral"
        ),
        "distribution": distribution,
        "duration_seconds": transcription.audio_duration_seconds,
    }


@router.get("/{transcription_id}/engagement")
async def get_engagement_dashboard_data(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get engagement metrics for dashboard visualization."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    engagement_metrics = transcription.engagement_metrics_json or {}

    if not engagement_metrics and transcription.diarization_json:
        # Calculate metrics on the fly if not cached
        engagement_metrics = diarization_service.calculate_engagement_metrics(
            transcription.diarization_json,
            transcription.sentiment_json,
        )

    # Get speaker roles
    speaker_roles = {}
    if transcription.diarization_json:
        speaker_roles = diarization_service.identify_speaker_roles(
            transcription.diarization_json
        )

    return {
        "speaker_count": transcription.speaker_count or 0,
        "duration_seconds": transcription.audio_duration_seconds or 0,
        "speaking_time": engagement_metrics.get("speaking_time", {}),
        "talk_ratio": engagement_metrics.get("talk_ratio", {}),
        "turn_count": engagement_metrics.get("turn_count", {}),
        "average_turn_length": engagement_metrics.get("average_turn_length", {}),
        "engagement_scores": engagement_metrics.get("engagement_score", {}),
        "interruptions": engagement_metrics.get("interruptions", []),
        "speaker_roles": speaker_roles,
    }


@router.get("/{transcription_id}/entities")
async def get_entities_data(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get extracted entities for visualization."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    if not transcription.entities_json:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Entity data not available",
        )

    entities = transcription.entities_json

    # Calculate totals
    total_entities = sum(len(v) for v in entities.values() if isinstance(v, list))

    return {
        "entities": entities,
        "total_entities": total_entities,
        "by_type": {
            key: {"count": len(value), "items": value[:10]}  # First 10 of each type
            for key, value in entities.items()
            if isinstance(value, list)
        },
    }


@router.get("/dashboard")
async def get_dashboard_stats(
    db: DBSession,
    current_user: CurrentUser,
):
    """Get overall dashboard statistics for the current user."""
    # Build base query
    base_query = select(Transcription).where(Transcription.user_id == current_user.id)

    # Admin can see all stats
    if current_user.role == UserRole.ADMIN:
        base_query = select(Transcription)

    # Get counts by status
    status_counts = {}
    for status_value in TranscriptionStatus:
        count_query = select(func.count()).select_from(
            base_query.where(Transcription.status == status_value).subquery()
        )
        count = (await db.execute(count_query)).scalar() or 0
        status_counts[status_value.value] = count

    # Get total transcriptions
    total_query = select(func.count()).select_from(base_query.subquery())
    total = (await db.execute(total_query)).scalar() or 0

    # Get total minutes transcribed
    duration_query = select(func.sum(Transcription.audio_duration_seconds)).select_from(
        base_query.where(Transcription.status == TranscriptionStatus.COMPLETED).subquery()
    )
    total_seconds = (await db.execute(duration_query)).scalar() or 0
    total_minutes = total_seconds // 60

    # Get recent transcriptions
    recent_query = base_query.order_by(Transcription.created_at.desc()).limit(5)
    recent_result = await db.execute(recent_query)
    recent = recent_result.scalars().all()

    return {
        "total_transcriptions": total,
        "status_breakdown": status_counts,
        "total_minutes_transcribed": total_minutes,
        "recent_transcriptions": [
            {
                "id": t.id,
                "filename": t.original_filename,
                "status": t.status.value,
                "created_at": t.created_at,
            }
            for t in recent
        ],
    }


@router.get("/{transcription_id}/insights")
async def get_all_insights(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get all insights for a transcription in one request."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    if transcription.status != TranscriptionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insights only available for completed transcriptions",
        )

    return {
        "id": transcription.id,
        "filename": transcription.original_filename,
        "duration_seconds": transcription.audio_duration_seconds,
        "speaker_count": transcription.speaker_count,
        "llm_provider": transcription.llm_provider,
        "summaries": {
            "executive": transcription.summary_executive,
            "technical": transcription.summary_technical,
            "commercial": transcription.summary_commercial,
        },
        "sentiment": transcription.sentiment_json,
        "entities": transcription.entities_json,
        "word_frequency": transcription.word_frequency_json,
        "engagement_metrics": transcription.engagement_metrics_json,
        "processed_at": transcription.processed_at,
    }
