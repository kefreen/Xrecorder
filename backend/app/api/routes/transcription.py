"""Transcription routes for status and results."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DBSession
from app.core.logging import get_logger
from app.models.transcription import Transcription, TranscriptionStatus
from app.models.user import UserRole
from app.schemas.transcription import (
    TranscriptionListResponse,
    TranscriptionResponse,
    TranscriptionRetryRequest,
    TranscriptionSummaryRequest,
)
from app.workers.tasks import regenerate_summary, retry_failed_transcription

logger = get_logger(__name__)

router = APIRouter(prefix="/transcriptions", tags=["Transcriptions"])


@router.get("/", response_model=TranscriptionListResponse)
async def list_transcriptions(
    db: DBSession,
    current_user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status_filter: Annotated[TranscriptionStatus | None, Query(alias="status")] = None,
):
    """List transcriptions for the current user.

    Supports pagination and optional status filtering.
    """
    # Build query
    query = select(Transcription).where(Transcription.user_id == current_user.id)

    # Admin can see all transcriptions
    if current_user.role == UserRole.ADMIN:
        query = select(Transcription)

    # Apply status filter
    if status_filter:
        query = query.where(Transcription.status == status_filter)

    # Order by created_at descending
    query = query.order_by(Transcription.created_at.desc())

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Apply pagination
    query = query.offset((page - 1) * page_size).limit(page_size)

    # Execute query
    result = await db.execute(query)
    transcriptions = result.scalars().all()

    # Calculate total pages
    total_pages = (total + page_size - 1) // page_size

    return TranscriptionListResponse(
        items=[TranscriptionResponse.model_validate(t) for t in transcriptions],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{transcription_id}", response_model=TranscriptionResponse)
async def get_transcription(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get a specific transcription by ID."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Check ownership (admins can see all)
    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    return transcription


@router.get("/{transcription_id}/status")
async def get_transcription_status(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get the processing status of a transcription."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Check ownership
    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this transcription",
        )

    return {
        "id": transcription.id,
        "status": transcription.status,
        "error_message": transcription.error_message,
        "created_at": transcription.created_at,
        "processed_at": transcription.processed_at,
        "retry_count": transcription.retry_count,
    }


@router.delete("/{transcription_id}")
async def delete_transcription(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Delete a transcription."""
    import os

    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Check ownership
    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this transcription",
        )

    # Delete file if exists
    if transcription.file_path and os.path.exists(transcription.file_path):
        try:
            os.remove(transcription.file_path)
        except OSError:
            pass

    await db.delete(transcription)
    await db.commit()

    logger.info(
        "transcription_deleted",
        transcription_id=str(transcription_id),
        user_id=str(current_user.id),
    )

    return {"message": "Transcription deleted successfully"}


@router.post("/{transcription_id}/retry")
async def retry_transcription(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    request: TranscriptionRetryRequest | None = None,
):
    """Retry a failed transcription."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Check ownership
    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to retry this transcription",
        )

    if not transcription.can_retry:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transcription cannot be retried (max retries exceeded or not failed)",
        )

    # Queue retry
    retry_failed_transcription.delay(str(transcription_id))

    return {
        "message": "Transcription queued for retry",
        "retry_count": transcription.retry_count + 1,
    }


@router.post("/{transcription_id}/regenerate-summary")
async def regenerate_transcription_summary(
    transcription_id: UUID,
    request: TranscriptionSummaryRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    """Regenerate a specific summary type for a transcription."""
    result = await db.execute(
        select(Transcription).where(Transcription.id == transcription_id)
    )
    transcription = result.scalar_one_or_none()

    if not transcription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcription not found",
        )

    # Check ownership
    if transcription.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this transcription",
        )

    if transcription.status != TranscriptionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only regenerate summary for completed transcriptions",
        )

    # Queue summary regeneration
    regenerate_summary.delay(
        str(transcription_id),
        request.summary_type,
        request.llm_provider,
    )

    return {
        "message": f"Summary regeneration queued for {request.summary_type}",
        "summary_type": request.summary_type,
    }


@router.get("/{transcription_id}/transcript")
async def get_transcript_text(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get just the transcript text for a transcription."""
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

    if not transcription.transcript_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript not available yet",
        )

    return {
        "transcript_text": transcription.transcript_text,
        "transcript_json": transcription.transcript_json,
        "duration_seconds": transcription.audio_duration_seconds,
    }


@router.get("/{transcription_id}/diarization")
async def get_diarization(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get speaker diarization data for a transcription."""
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

    return {
        "diarization_json": transcription.diarization_json,
        "speaker_count": transcription.speaker_count,
        "engagement_metrics": transcription.engagement_metrics_json,
    }


@router.get("/{transcription_id}/summaries")
async def get_summaries(
    transcription_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    """Get all summaries for a transcription."""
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

    return {
        "executive": transcription.summary_executive,
        "technical": transcription.summary_technical,
        "commercial": transcription.summary_commercial,
        "llm_provider": transcription.llm_provider,
    }
