"""Google Speech-to-Text transcription service."""

import os
from typing import Any

from google.cloud import speech_v1p1beta1 as speech
from google.cloud import storage

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TranscriptionService:
    """Service for audio/video transcription using Google Speech-to-Text."""

    def __init__(self):
        """Initialize the transcription service with lazy loading."""
        self._client = None
        self._storage_client = None

    @property
    def client(self):
        """Lazy load the Speech client."""
        if self._client is None:
            self._client = speech.SpeechClient()
        return self._client

    @property
    def storage_client(self):
        """Lazy load the Storage client."""
        if self._storage_client is None:
            self._storage_client = storage.Client()
        return self._storage_client

    async def transcribe_file(
        self,
        file_path: str,
        language_code: str = "pt-BR",
        enable_diarization: bool = True,
        min_speaker_count: int = 2,
        max_speaker_count: int = 6,
    ) -> dict[str, Any]:
        """Transcribe an audio/video file.

        Args:
            file_path: Path to the audio/video file.
            language_code: Language code for transcription.
            enable_diarization: Whether to enable speaker diarization.
            min_speaker_count: Minimum expected speakers.
            max_speaker_count: Maximum expected speakers.

        Returns:
            Dictionary with transcription results.
        """
        try:
            logger.info(
                "starting_transcription",
                file_path=file_path,
                language=language_code,
                diarization=enable_diarization,
            )

            # Upload file to GCS for long audio files
            gcs_uri = await self._upload_to_gcs(file_path)

            # Configure recognition
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.ENCODING_UNSPECIFIED,
                sample_rate_hertz=16000,
                language_code=language_code,
                enable_automatic_punctuation=True,
                enable_word_time_offsets=True,
                enable_word_confidence=True,
                model="latest_long",  # Best for long audio
                use_enhanced=True,
            )

            if enable_diarization:
                diarization_config = speech.SpeakerDiarizationConfig(
                    enable_speaker_diarization=True,
                    min_speaker_count=min_speaker_count,
                    max_speaker_count=max_speaker_count,
                )
                config.diarization_config = diarization_config

            audio = speech.RecognitionAudio(uri=gcs_uri)

            # Use long running recognize for files > 1 minute
            operation = self.client.long_running_recognize(
                config=config,
                audio=audio,
            )

            logger.info("waiting_for_transcription", operation=operation.operation.name)

            # Wait for operation to complete
            response = operation.result(timeout=3600)  # 1 hour timeout

            # Process results
            result = self._process_response(response, enable_diarization)

            # Clean up GCS file
            await self._delete_from_gcs(gcs_uri)

            logger.info(
                "transcription_completed",
                duration_seconds=result.get("duration_seconds", 0),
                speaker_count=result.get("speaker_count", 0),
            )

            return result

        except Exception as e:
            logger.error("transcription_failed", error=str(e), file_path=file_path)
            raise

    async def transcribe_short_audio(
        self,
        audio_content: bytes,
        language_code: str = "pt-BR",
    ) -> dict[str, Any]:
        """Transcribe short audio content (< 1 minute).

        Args:
            audio_content: Audio content as bytes.
            language_code: Language code for transcription.

        Returns:
            Dictionary with transcription results.
        """
        try:
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.ENCODING_UNSPECIFIED,
                sample_rate_hertz=16000,
                language_code=language_code,
                enable_automatic_punctuation=True,
                enable_word_time_offsets=True,
            )

            audio = speech.RecognitionAudio(content=audio_content)

            response = self.client.recognize(config=config, audio=audio)

            return self._process_response(response, enable_diarization=False)

        except Exception as e:
            logger.error("short_transcription_failed", error=str(e))
            raise

    def _process_response(
        self,
        response: speech.RecognizeResponse,
        enable_diarization: bool = False,
    ) -> dict[str, Any]:
        """Process the Speech-to-Text API response.

        Args:
            response: API response object.
            enable_diarization: Whether diarization was enabled.

        Returns:
            Processed transcription results.
        """
        transcript_parts = []
        words_with_timing = []
        diarization_result = {}
        total_duration = 0

        for result in response.results:
            alternative = result.alternatives[0] if result.alternatives else None
            if not alternative:
                continue

            transcript_parts.append(alternative.transcript)

            # Process words with timing
            for word_info in alternative.words:
                word_data = {
                    "word": word_info.word,
                    "start_time": word_info.start_time.total_seconds(),
                    "end_time": word_info.end_time.total_seconds(),
                    "confidence": word_info.confidence if hasattr(word_info, 'confidence') else None,
                }

                if enable_diarization and hasattr(word_info, 'speaker_tag'):
                    word_data["speaker_tag"] = word_info.speaker_tag

                words_with_timing.append(word_data)

                # Track total duration
                if word_info.end_time.total_seconds() > total_duration:
                    total_duration = word_info.end_time.total_seconds()

        # Build full transcript
        full_transcript = " ".join(transcript_parts)

        # Process diarization if enabled
        speaker_count = 0
        if enable_diarization and words_with_timing:
            diarization_result = self._process_diarization(words_with_timing)
            speaker_count = len(diarization_result.get("speakers", {}))

        return {
            "transcript_text": full_transcript,
            "transcript_json": {
                "words": words_with_timing,
                "segments": self._create_segments(words_with_timing),
            },
            "diarization_json": diarization_result,
            "speaker_count": speaker_count,
            "duration_seconds": int(total_duration),
        }

    def _process_diarization(self, words: list[dict]) -> dict[str, Any]:
        """Process diarization from word data.

        Args:
            words: List of words with speaker tags.

        Returns:
            Diarization results organized by speaker.
        """
        speakers = {}
        current_speaker = None
        current_segment = None

        for word in words:
            speaker_tag = word.get("speaker_tag", 0)
            speaker_id = f"Speaker_{speaker_tag}"

            if speaker_id not in speakers:
                speakers[speaker_id] = {
                    "segments": [],
                    "total_words": 0,
                    "total_time": 0,
                }

            # Check if continuing same speaker segment
            if current_speaker == speaker_id and current_segment:
                current_segment["text"] += " " + word["word"]
                current_segment["end_time"] = word["end_time"]
                current_segment["word_count"] += 1
            else:
                # Save previous segment
                if current_segment and current_speaker:
                    speakers[current_speaker]["segments"].append(current_segment)
                    duration = current_segment["end_time"] - current_segment["start_time"]
                    speakers[current_speaker]["total_time"] += duration

                # Start new segment
                current_speaker = speaker_id
                current_segment = {
                    "text": word["word"],
                    "start_time": word["start_time"],
                    "end_time": word["end_time"],
                    "word_count": 1,
                }

            speakers[speaker_id]["total_words"] += 1

        # Don't forget the last segment
        if current_segment and current_speaker:
            speakers[current_speaker]["segments"].append(current_segment)
            duration = current_segment["end_time"] - current_segment["start_time"]
            speakers[current_speaker]["total_time"] += duration

        return {"speakers": speakers}

    def _create_segments(
        self,
        words: list[dict],
        max_segment_duration: float = 30.0,
    ) -> list[dict]:
        """Create text segments from words.

        Args:
            words: List of words with timing.
            max_segment_duration: Maximum segment duration in seconds.

        Returns:
            List of text segments.
        """
        if not words:
            return []

        segments = []
        current_segment = {
            "text": "",
            "start_time": words[0]["start_time"],
            "end_time": words[0]["end_time"],
        }

        for word in words:
            # Check if we should start a new segment
            segment_duration = word["end_time"] - current_segment["start_time"]

            if segment_duration > max_segment_duration:
                segments.append(current_segment)
                current_segment = {
                    "text": word["word"],
                    "start_time": word["start_time"],
                    "end_time": word["end_time"],
                }
            else:
                if current_segment["text"]:
                    current_segment["text"] += " " + word["word"]
                else:
                    current_segment["text"] = word["word"]
                current_segment["end_time"] = word["end_time"]

        # Add last segment
        if current_segment["text"]:
            segments.append(current_segment)

        return segments

    async def _upload_to_gcs(self, file_path: str) -> str:
        """Upload a file to Google Cloud Storage.

        Args:
            file_path: Local file path.

        Returns:
            GCS URI for the uploaded file.
        """
        bucket = self.storage_client.bucket(settings.GCS_BUCKET_NAME)
        blob_name = f"transcriptions/{os.path.basename(file_path)}"
        blob = bucket.blob(blob_name)

        blob.upload_from_filename(file_path)

        gcs_uri = f"gs://{settings.GCS_BUCKET_NAME}/{blob_name}"
        logger.info("file_uploaded_to_gcs", uri=gcs_uri)

        return gcs_uri

    async def _delete_from_gcs(self, gcs_uri: str) -> None:
        """Delete a file from Google Cloud Storage.

        Args:
            gcs_uri: GCS URI of the file to delete.
        """
        try:
            # Parse URI
            parts = gcs_uri.replace("gs://", "").split("/", 1)
            bucket_name = parts[0]
            blob_name = parts[1] if len(parts) > 1 else ""

            bucket = self.storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_name)
            blob.delete()

            logger.info("file_deleted_from_gcs", uri=gcs_uri)
        except Exception as e:
            logger.warning("failed_to_delete_from_gcs", uri=gcs_uri, error=str(e))

    async def get_supported_languages(self) -> list[dict]:
        """Get list of supported languages.

        Returns:
            List of supported languages with codes and names.
        """
        return [
            {"code": "pt-BR", "name": "Portuguese (Brazil)"},
            {"code": "en-US", "name": "English (US)"},
            {"code": "es-PE", "name": "Spanish (Peru)"},
            {"code": "es-ES", "name": "Spanish (Spain)"},
            {"code": "fr-FR", "name": "French (France)"},
            {"code": "de-DE", "name": "German (Germany)"},
            {"code": "it-IT", "name": "Italian (Italy)"},
            {"code": "ja-JP", "name": "Japanese (Japan)"},
            {"code": "zh-CN", "name": "Chinese (Simplified)"},
        ]


# Singleton instance
transcription_service = TranscriptionService()
