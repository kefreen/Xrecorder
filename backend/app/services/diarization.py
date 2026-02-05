"""Speaker diarization service."""

from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


class DiarizationService:
    """Service for processing and analyzing speaker diarization results."""

    def process_diarization_results(
        self,
        diarization_json: dict[str, Any],
    ) -> dict[str, Any]:
        """Process raw diarization results into analysis metrics.

        Args:
            diarization_json: Raw diarization data from transcription.

        Returns:
            Processed diarization analysis.
        """
        if not diarization_json or "speakers" not in diarization_json:
            return {}

        speakers = diarization_json["speakers"]

        # Calculate metrics
        metrics = {
            "speaker_count": len(speakers),
            "speakers": {},
            "conversation_flow": [],
            "interruptions": [],
        }

        total_time = sum(s.get("total_time", 0) for s in speakers.values())

        for speaker_id, data in speakers.items():
            speaker_time = data.get("total_time", 0)
            metrics["speakers"][speaker_id] = {
                "total_time": speaker_time,
                "total_words": data.get("total_words", 0),
                "segment_count": len(data.get("segments", [])),
                "talk_ratio": (speaker_time / total_time * 100) if total_time > 0 else 0,
                "average_segment_length": (
                    speaker_time / len(data.get("segments", [1]))
                    if data.get("segments") else 0
                ),
            }

        # Build conversation flow
        all_segments = []
        for speaker_id, data in speakers.items():
            for segment in data.get("segments", []):
                all_segments.append({
                    "speaker_id": speaker_id,
                    "start_time": segment["start_time"],
                    "end_time": segment["end_time"],
                    "text": segment.get("text", ""),
                })

        # Sort by start time
        all_segments.sort(key=lambda x: x["start_time"])
        metrics["conversation_flow"] = all_segments

        # Detect interruptions (overlapping speech)
        metrics["interruptions"] = self._detect_interruptions(all_segments)

        return metrics

    def _detect_interruptions(
        self,
        segments: list[dict[str, Any]],
        overlap_threshold: float = 0.5,
    ) -> list[dict[str, Any]]:
        """Detect interruptions based on overlapping speech.

        Args:
            segments: Sorted list of speech segments.
            overlap_threshold: Minimum overlap in seconds to count as interruption.

        Returns:
            List of detected interruptions.
        """
        interruptions = []

        for i in range(len(segments) - 1):
            current = segments[i]
            next_segment = segments[i + 1]

            # Check for overlap
            if next_segment["start_time"] < current["end_time"]:
                overlap = current["end_time"] - next_segment["start_time"]

                if overlap >= overlap_threshold:
                    interruptions.append({
                        "interrupted_speaker": current["speaker_id"],
                        "interrupting_speaker": next_segment["speaker_id"],
                        "time": next_segment["start_time"],
                        "overlap_duration": overlap,
                    })

        return interruptions

    def calculate_engagement_metrics(
        self,
        diarization_json: dict[str, Any],
        sentiment_json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Calculate engagement metrics from diarization and sentiment.

        Args:
            diarization_json: Diarization results.
            sentiment_json: Optional sentiment analysis results.

        Returns:
            Engagement metrics dictionary.
        """
        metrics = {
            "speaking_time": {},
            "talk_ratio": {},
            "interruptions": [],
            "turn_count": {},
            "average_turn_length": {},
            "engagement_score": {},
        }

        if not diarization_json or "speakers" not in diarization_json:
            return metrics

        speakers = diarization_json["speakers"]
        total_time = sum(s.get("total_time", 0) for s in speakers.values())

        for speaker_id, data in speakers.items():
            speaker_time = data.get("total_time", 0)
            segment_count = len(data.get("segments", []))

            metrics["speaking_time"][speaker_id] = speaker_time
            metrics["talk_ratio"][speaker_id] = (
                round(speaker_time / total_time * 100, 1)
                if total_time > 0 else 0
            )
            metrics["turn_count"][speaker_id] = segment_count
            metrics["average_turn_length"][speaker_id] = (
                round(speaker_time / segment_count, 1)
                if segment_count > 0 else 0
            )

            # Calculate engagement score (0-100)
            # Based on participation, turn-taking, and sentiment
            participation_score = min(
                metrics["talk_ratio"][speaker_id] * 2, 50
            )  # Max 50 points
            turn_score = min(segment_count * 2, 30)  # Max 30 points

            # Add sentiment bonus if available
            sentiment_bonus = 0
            if sentiment_json and "segments" in sentiment_json:
                speaker_sentiments = [
                    s.get("score", 0)
                    for s in sentiment_json["segments"]
                    if s.get("speaker_id") == speaker_id
                ]
                if speaker_sentiments:
                    avg_sentiment = sum(speaker_sentiments) / len(speaker_sentiments)
                    sentiment_bonus = (avg_sentiment + 1) * 10  # -1 to 1 -> 0 to 20

            metrics["engagement_score"][speaker_id] = round(
                participation_score + turn_score + sentiment_bonus, 1
            )

        # Add interruptions
        processed = self.process_diarization_results(diarization_json)
        metrics["interruptions"] = processed.get("interruptions", [])

        return metrics

    def identify_speaker_roles(
        self,
        diarization_json: dict[str, Any],
    ) -> dict[str, str]:
        """Attempt to identify speaker roles based on patterns.

        Args:
            diarization_json: Diarization results.

        Returns:
            Dictionary mapping speaker IDs to potential roles.
        """
        if not diarization_json or "speakers" not in diarization_json:
            return {}

        speakers = diarization_json["speakers"]
        roles = {}

        # Simple heuristics for role identification
        speaker_metrics = []
        for speaker_id, data in speakers.items():
            speaker_metrics.append({
                "id": speaker_id,
                "total_time": data.get("total_time", 0),
                "segment_count": len(data.get("segments", [])),
            })

        # Sort by total speaking time
        speaker_metrics.sort(key=lambda x: x["total_time"], reverse=True)

        # Assign roles based on patterns
        for i, speaker in enumerate(speaker_metrics):
            if i == 0:
                # Most talkative could be presenter/salesperson
                if speaker["total_time"] > sum(s["total_time"] for s in speaker_metrics) * 0.5:
                    roles[speaker["id"]] = "presenter"
                else:
                    roles[speaker["id"]] = "participant_1"
            else:
                roles[speaker["id"]] = f"participant_{i + 1}"

        return roles


# Singleton instance
diarization_service = DiarizationService()
