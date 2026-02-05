"""Transcription schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.transcription import TranscriptionLanguage, TranscriptionStatus


class TranscriptionBase(BaseModel):
    """Base transcription schema."""
    language: TranscriptionLanguage = TranscriptionLanguage.PT_BR


class TranscriptionCreate(TranscriptionBase):
    """Schema for creating a transcription."""
    original_filename: str
    mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None


class TranscriptionUpdate(BaseModel):
    """Schema for updating a transcription."""
    language: Optional[TranscriptionLanguage] = None
    status: Optional[TranscriptionStatus] = None


class SentimentSegment(BaseModel):
    """Schema for sentiment analysis segment."""
    start_time: float
    end_time: float
    score: float = Field(..., ge=-1, le=1)
    label: str  # positive, negative, neutral


class EntityExtraction(BaseModel):
    """Schema for extracted entities."""
    names: list[str] = []
    dates: list[str] = []
    values: list[str] = []
    organizations: list[str] = []
    locations: list[str] = []


class DiarizationSegment(BaseModel):
    """Schema for diarization segment."""
    speaker_id: str
    start_time: float
    end_time: float
    text: str


class EngagementMetrics(BaseModel):
    """Schema for engagement metrics."""
    speaking_time: dict[str, float] = {}  # speaker_id: seconds
    interruptions: list[dict[str, Any]] = []
    talk_ratio: dict[str, float] = {}  # speaker_id: percentage
    average_segment_length: dict[str, float] = {}


class TranscriptionResponse(TranscriptionBase):
    """Schema for transcription response."""
    id: UUID
    user_id: UUID
    filename: str
    original_filename: str
    file_path: Optional[str] = None
    file_size_bytes: Optional[int] = None
    mime_type: Optional[str] = None
    status: TranscriptionStatus
    audio_duration_seconds: Optional[int] = None
    llm_provider: Optional[str] = None

    # Transcription results
    transcript_text: Optional[str] = None
    transcript_json: Optional[dict[str, Any]] = None

    # Diarization
    diarization_json: Optional[dict[str, Any]] = None
    speaker_count: Optional[int] = None

    # Analysis
    sentiment_json: Optional[dict[str, Any]] = None
    entities_json: Optional[dict[str, Any]] = None

    # Summaries
    summary_executive: Optional[str] = None
    summary_technical: Optional[str] = None
    summary_commercial: Optional[str] = None

    # Visualizations
    word_frequency_json: Optional[dict[str, int]] = None
    engagement_metrics_json: Optional[dict[str, Any]] = None

    # Error handling
    error_message: Optional[str] = None
    retry_count: int = 0

    # Timestamps
    created_at: datetime
    updated_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TranscriptionListResponse(BaseModel):
    """Schema for paginated transcription list."""
    items: list[TranscriptionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class TranscriptionUploadResponse(BaseModel):
    """Schema for upload response."""
    id: UUID
    filename: str
    status: TranscriptionStatus
    message: str = "File uploaded successfully. Processing will begin shortly."


class TranscriptionSummaryRequest(BaseModel):
    """Schema for requesting a specific summary type."""
    summary_type: str = Field(..., pattern="^(executive|technical|commercial)$")
    llm_provider: Optional[str] = None  # Override default LLM


class TranscriptionRetryRequest(BaseModel):
    """Schema for retrying a failed transcription."""
    reset_status: bool = True
