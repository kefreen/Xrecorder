"""Tests for transcription service."""

import pytest
from unittest.mock import MagicMock, patch

from app.services.transcription import TranscriptionService


class TestProcessDiarization:
    def test_empty_words(self):
        service = TranscriptionService()
        result = service._process_diarization([])
        assert result == {"speakers": {}}

    def test_single_speaker(self):
        service = TranscriptionService()
        words = [
            {"word": "Hello", "start_time": 0, "end_time": 1, "speaker_tag": 1},
            {"word": "world", "start_time": 1, "end_time": 2, "speaker_tag": 1},
        ]
        result = service._process_diarization(words)
        assert "Speaker_1" in result["speakers"]
        assert result["speakers"]["Speaker_1"]["total_words"] == 2

    def test_multiple_speakers(self):
        service = TranscriptionService()
        words = [
            {"word": "Hi", "start_time": 0, "end_time": 1, "speaker_tag": 1},
            {"word": "Hello", "start_time": 1, "end_time": 2, "speaker_tag": 2},
        ]
        result = service._process_diarization(words)
        assert len(result["speakers"]) == 2

    def test_speaker_switching(self):
        service = TranscriptionService()
        words = [
            {"word": "Hello", "start_time": 0, "end_time": 1, "speaker_tag": 1},
            {"word": "Hi", "start_time": 1, "end_time": 2, "speaker_tag": 2},
            {"word": "Thanks", "start_time": 2, "end_time": 3, "speaker_tag": 1},
        ]
        result = service._process_diarization(words)
        assert len(result["speakers"]["Speaker_1"]["segments"]) == 2


class TestCreateSegments:
    def test_empty_words(self):
        service = TranscriptionService()
        assert service._create_segments([]) == []

    def test_single_word(self):
        service = TranscriptionService()
        words = [{"word": "Hello", "start_time": 0, "end_time": 1}]
        result = service._create_segments(words)
        assert len(result) == 1
        assert result[0]["text"] == "Hello"

    def test_segment_splitting(self):
        service = TranscriptionService()
        words = [
            {"word": "Word", "start_time": i, "end_time": i + 1}
            for i in range(0, 70)
        ]
        result = service._create_segments(words, max_segment_duration=30)
        assert len(result) > 1

    def test_continuous_segment(self):
        service = TranscriptionService()
        words = [
            {"word": "Hello", "start_time": 0, "end_time": 1},
            {"word": "World", "start_time": 1, "end_time": 2},
        ]
        result = service._create_segments(words, max_segment_duration=30)
        assert len(result) == 1
        assert result[0]["text"] == "Hello World"


class TestGetSupportedLanguages:
    @pytest.mark.asyncio
    async def test_returns_languages(self):
        service = TranscriptionService()
        languages = await service.get_supported_languages()
        assert len(languages) > 0
        codes = [l["code"] for l in languages]
        assert "pt-BR" in codes
        assert "en-US" in codes
