"""Tests for sentiment service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.sentiment import SentimentService, sentiment_service


class TestCalculateTrend:
    def test_stable_with_single_score(self):
        service = SentimentService()
        assert service._calculate_trend([0.5]) == "stable"

    def test_stable_with_similar_scores(self):
        service = SentimentService()
        assert service._calculate_trend([0.3, 0.4, 0.3, 0.4]) == "stable"

    def test_improving_trend(self):
        service = SentimentService()
        assert service._calculate_trend([-0.5, -0.3, 0.3, 0.5]) == "improving"

    def test_declining_trend(self):
        service = SentimentService()
        assert service._calculate_trend([0.5, 0.3, -0.3, -0.5]) == "declining"

    def test_empty_scores(self):
        service = SentimentService()
        assert service._calculate_trend([]) == "stable"


class TestFormatTime:
    def test_zero_seconds(self):
        service = SentimentService()
        assert service._format_time(0) == "00:00"

    def test_seconds_only(self):
        service = SentimentService()
        assert service._format_time(45) == "00:45"

    def test_minutes_and_seconds(self):
        service = SentimentService()
        assert service._format_time(125) == "02:05"

    def test_exact_minutes(self):
        service = SentimentService()
        assert service._format_time(60) == "01:00"


class TestGenerateSentimentTimeline:
    def test_empty_segments(self):
        service = SentimentService()
        result = service.generate_sentiment_timeline({"segments": []})
        assert result == []

    def test_no_segments_key(self):
        service = SentimentService()
        result = service.generate_sentiment_timeline({})
        assert result == []

    def test_single_segment(self):
        service = SentimentService()
        result = service.generate_sentiment_timeline({
            "segments": [
                {"text": "Hello", "start_time": 0, "end_time": 5, "score": 0.5, "label": "positive"}
            ]
        }, interval_seconds=60)
        assert len(result) == 1
        assert result[0]["score"] == 0.5
        assert result[0]["dominant_sentiment"] == "positive"

    def test_multiple_intervals(self):
        service = SentimentService()
        result = service.generate_sentiment_timeline({
            "segments": [
                {"text": "Good", "start_time": 10, "end_time": 20, "score": 0.8, "label": "positive"},
                {"text": "Bad", "start_time": 70, "end_time": 80, "score": -0.5, "label": "negative"},
            ]
        }, interval_seconds=60)
        assert len(result) == 2

    def test_zero_max_time(self):
        service = SentimentService()
        result = service.generate_sentiment_timeline({
            "segments": [{"text": "x", "start_time": 0, "end_time": 0, "score": 0}]
        })
        assert result == []


class TestAnalyzeTranscriptSentiment:
    @pytest.mark.asyncio
    @patch("app.services.sentiment.get_llm_provider")
    async def test_analyze_success(self, mock_get_provider):
        mock_provider = MagicMock()
        mock_provider.name = "test_provider"
        mock_provider.analyze_sentiment = AsyncMock(return_value=[
            {"text": "Good day", "start_time": 0, "end_time": 5, "score": 0.7, "label": "positive"},
            {"text": "Bad news", "start_time": 5, "end_time": 10, "score": -0.5, "label": "negative"},
        ])
        mock_get_provider.return_value = mock_provider

        service = SentimentService()
        result = await service.analyze_transcript_sentiment(
            {"segments": [{"text": "Good day", "start_time": 0, "end_time": 5}]},
        )

        assert "segments" in result
        assert "overall_sentiment" in result
        assert "sentiment_distribution" in result
        assert result["provider"] == "test_provider"

    @pytest.mark.asyncio
    async def test_analyze_empty_segments(self):
        service = SentimentService()
        result = await service.analyze_transcript_sentiment({"segments": []})
        assert result["segments"] == []
        assert result["overall_sentiment"] == 0

    @pytest.mark.asyncio
    async def test_analyze_no_segments_key(self):
        service = SentimentService()
        result = await service.analyze_transcript_sentiment({})
        assert result["overall_sentiment"] == 0


class TestAnalyzeSpeakerSentiment:
    @pytest.mark.asyncio
    async def test_empty_diarization(self):
        service = SentimentService()
        result = await service.analyze_speaker_sentiment({})
        assert result == {}

    @pytest.mark.asyncio
    async def test_no_speakers_key(self):
        service = SentimentService()
        result = await service.analyze_speaker_sentiment({"other": "data"})
        assert result == {}

    @pytest.mark.asyncio
    @patch("app.services.sentiment.get_llm_provider")
    async def test_speaker_with_no_segments(self, mock_get_provider):
        mock_provider = MagicMock()
        mock_provider.name = "test"
        mock_get_provider.return_value = mock_provider

        service = SentimentService()
        result = await service.analyze_speaker_sentiment({
            "speakers": {"Speaker_1": {"segments": [], "total_words": 0}}
        })
        assert "speakers" in result
        assert result["speakers"]["Speaker_1"]["overall_sentiment"] == 0
