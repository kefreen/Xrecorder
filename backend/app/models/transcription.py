"""Transcription model."""

from enum import Enum as PyEnum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.models.base import Base


class TranscriptionStatus(str, PyEnum):
    """Transcription processing status."""
    PENDING = "pending"
    UPLOADING = "uploading"
    PROCESSING = "processing"
    TRANSCRIBING = "transcribing"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


class TranscriptionLanguage(str, PyEnum):
    """Supported transcription languages."""
    PT_BR = "pt-BR"
    EN_US = "en-US"
    ES_PE = "es-PE"


class Transcription(Base):
    """Transcription model for audio/video processing results."""

    __tablename__ = "transcriptions"

    # User relationship
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    user = relationship("User", back_populates="transcriptions")

    # File information
    filename = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_path = Column(String(1000), nullable=True)
    file_size_bytes = Column(Integer, nullable=True)
    mime_type = Column(String(100), nullable=True)

    # Processing metadata
    language = Column(Enum(TranscriptionLanguage), default=TranscriptionLanguage.PT_BR, nullable=False)
    status = Column(Enum(TranscriptionStatus), default=TranscriptionStatus.PENDING, nullable=False)
    audio_duration_seconds = Column(Integer, nullable=True)
    llm_provider = Column(String(50), nullable=True)  # Which LLM was used

    # Transcription results
    transcript_text = Column(Text, nullable=True)
    transcript_json = Column(JSONB, nullable=True)  # Full transcript with timestamps

    # Diarization results
    diarization_json = Column(JSONB, nullable=True)  # {speaker_id: segments[]}
    speaker_count = Column(Integer, nullable=True)

    # Analysis results (from LLM)
    sentiment_json = Column(JSONB, nullable=True)  # {segments: [{start, end, score, label}]}
    entities_json = Column(JSONB, nullable=True)  # {names: [], dates: [], values: [], organizations: []}

    # Summaries
    summary_executive = Column(Text, nullable=True)
    summary_technical = Column(Text, nullable=True)
    summary_commercial = Column(Text, nullable=True)

    # Word frequency for word cloud
    word_frequency_json = Column(JSONB, nullable=True)  # {word: count}

    # Engagement metrics
    engagement_metrics_json = Column(JSONB, nullable=True)  # {speaking_time: {}, interruptions: [], etc}

    # Error handling
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    # Timestamps
    processed_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<Transcription {self.filename} ({self.status})>"

    @property
    def is_completed(self) -> bool:
        """Check if transcription is completed."""
        return self.status == TranscriptionStatus.COMPLETED

    @property
    def is_failed(self) -> bool:
        """Check if transcription failed."""
        return self.status == TranscriptionStatus.FAILED

    @property
    def can_retry(self) -> bool:
        """Check if transcription can be retried."""
        return self.is_failed and self.retry_count < 3

    def mark_processing(self) -> None:
        """Mark transcription as processing."""
        self.status = TranscriptionStatus.PROCESSING

    def mark_transcribing(self) -> None:
        """Mark transcription as transcribing."""
        self.status = TranscriptionStatus.TRANSCRIBING

    def mark_analyzing(self) -> None:
        """Mark transcription as analyzing."""
        self.status = TranscriptionStatus.ANALYZING

    def mark_completed(self) -> None:
        """Mark transcription as completed."""
        self.status = TranscriptionStatus.COMPLETED
        self.processed_at = datetime.now(timezone.utc)

    def mark_failed(self, error_message: str) -> None:
        """Mark transcription as failed."""
        self.status = TranscriptionStatus.FAILED
        self.error_message = error_message
        self.retry_count += 1
