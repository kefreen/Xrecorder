"""Tests for diarization service."""

import pytest

from app.services.diarization import DiarizationService, diarization_service


class TestProcessDiarizationResults:
    def test_empty_input(self):
        service = DiarizationService()
        assert service.process_diarization_results({}) == {}

    def test_no_speakers_key(self):
        service = DiarizationService()
        assert service.process_diarization_results({"other": "data"}) == {}

    def test_single_speaker(self):
        service = DiarizationService()
        result = service.process_diarization_results({
            "speakers": {
                "Speaker_1": {
                    "segments": [
                        {"text": "Hello", "start_time": 0, "end_time": 5},
                    ],
                    "total_time": 5,
                    "total_words": 1,
                }
            }
        })
        assert result["speaker_count"] == 1
        assert "Speaker_1" in result["speakers"]
        assert result["speakers"]["Speaker_1"]["talk_ratio"] == 100.0

    def test_multiple_speakers(self):
        service = DiarizationService()
        result = service.process_diarization_results({
            "speakers": {
                "Speaker_1": {
                    "segments": [{"text": "Hi", "start_time": 0, "end_time": 5}],
                    "total_time": 5,
                    "total_words": 1,
                },
                "Speaker_2": {
                    "segments": [{"text": "Hello", "start_time": 5, "end_time": 10}],
                    "total_time": 5,
                    "total_words": 1,
                },
            }
        })
        assert result["speaker_count"] == 2
        assert result["speakers"]["Speaker_1"]["talk_ratio"] == 50.0
        assert result["speakers"]["Speaker_2"]["talk_ratio"] == 50.0


class TestDetectInterruptions:
    def test_no_overlap(self):
        service = DiarizationService()
        segments = [
            {"speaker_id": "A", "start_time": 0, "end_time": 5},
            {"speaker_id": "B", "start_time": 5, "end_time": 10},
        ]
        assert service._detect_interruptions(segments) == []

    def test_overlap_detected(self):
        service = DiarizationService()
        segments = [
            {"speaker_id": "A", "start_time": 0, "end_time": 6},
            {"speaker_id": "B", "start_time": 5, "end_time": 10},
        ]
        result = service._detect_interruptions(segments)
        assert len(result) == 1
        assert result[0]["interrupted_speaker"] == "A"
        assert result[0]["interrupting_speaker"] == "B"

    def test_small_overlap_ignored(self):
        service = DiarizationService()
        segments = [
            {"speaker_id": "A", "start_time": 0, "end_time": 5.3},
            {"speaker_id": "B", "start_time": 5, "end_time": 10},
        ]
        result = service._detect_interruptions(segments)
        assert len(result) == 0

    def test_empty_segments(self):
        service = DiarizationService()
        assert service._detect_interruptions([]) == []


class TestCalculateEngagementMetrics:
    def test_empty_diarization(self):
        service = DiarizationService()
        result = service.calculate_engagement_metrics({})
        assert result["speaking_time"] == {}

    def test_with_speakers(self):
        service = DiarizationService()
        result = service.calculate_engagement_metrics({
            "speakers": {
                "Speaker_1": {
                    "segments": [{"text": "Hi", "start_time": 0, "end_time": 5}],
                    "total_time": 5,
                    "total_words": 1,
                },
            }
        })
        assert "Speaker_1" in result["speaking_time"]
        assert "Speaker_1" in result["talk_ratio"]
        assert "Speaker_1" in result["engagement_score"]

    def test_with_sentiment(self):
        service = DiarizationService()
        result = service.calculate_engagement_metrics(
            {
                "speakers": {
                    "Speaker_1": {
                        "segments": [{"text": "Hi", "start_time": 0, "end_time": 5}],
                        "total_time": 5,
                        "total_words": 1,
                    },
                }
            },
            {"segments": [{"speaker_id": "Speaker_1", "score": 0.8}]},
        )
        assert result["engagement_score"]["Speaker_1"] > 0


class TestIdentifySpeakerRoles:
    def test_empty_input(self):
        service = DiarizationService()
        assert service.identify_speaker_roles({}) == {}

    def test_dominant_speaker_is_presenter(self):
        service = DiarizationService()
        result = service.identify_speaker_roles({
            "speakers": {
                "Speaker_1": {"segments": [{}] * 10, "total_time": 100},
                "Speaker_2": {"segments": [{}] * 2, "total_time": 20},
            }
        })
        assert result["Speaker_1"] == "presenter"
        assert result["Speaker_2"] == "participant_2"

    def test_balanced_speakers(self):
        service = DiarizationService()
        result = service.identify_speaker_roles({
            "speakers": {
                "Speaker_1": {"segments": [{}] * 5, "total_time": 50},
                "Speaker_2": {"segments": [{}] * 5, "total_time": 50},
            }
        })
        assert result["Speaker_1"] == "participant_1"
