"""Sentiment analysis service."""

from typing import Any

from app.core.logging import get_logger
from app.services.llm import get_llm_provider

logger = get_logger(__name__)


class SentimentService:
    """Service for analyzing sentiment in transcriptions."""

    async def analyze_transcript_sentiment(
        self,
        transcript_json: dict[str, Any],
        language: str = "pt-BR",
        llm_provider: str | None = None,
    ) -> dict[str, Any]:
        """Analyze sentiment for a transcript.

        Args:
            transcript_json: Transcript data with segments.
            language: Language code.
            llm_provider: LLM provider to use.

        Returns:
            Sentiment analysis results.
        """
        try:
            segments = transcript_json.get("segments", [])

            if not segments:
                return {"segments": [], "overall_sentiment": 0, "sentiment_distribution": {}}

            # Prepare segments for analysis
            analysis_segments = [
                {
                    "text": s.get("text", ""),
                    "start_time": s.get("start_time", 0),
                    "end_time": s.get("end_time", 0),
                }
                for s in segments
            ]

            # Get LLM provider and analyze
            provider = get_llm_provider(llm_provider)
            analyzed_segments = await provider.analyze_sentiment(
                analysis_segments, language
            )

            # Calculate overall sentiment
            scores = [s.get("score", 0) for s in analyzed_segments]
            overall_sentiment = sum(scores) / len(scores) if scores else 0

            # Calculate distribution
            distribution = {"positive": 0, "negative": 0, "neutral": 0}
            for segment in analyzed_segments:
                label = segment.get("label", "neutral")
                distribution[label] = distribution.get(label, 0) + 1

            return {
                "segments": analyzed_segments,
                "overall_sentiment": round(overall_sentiment, 3),
                "sentiment_distribution": distribution,
                "provider": provider.name,
            }

        except Exception as e:
            logger.error("sentiment_analysis_failed", error=str(e))
            raise

    async def analyze_speaker_sentiment(
        self,
        diarization_json: dict[str, Any],
        language: str = "pt-BR",
        llm_provider: str | None = None,
    ) -> dict[str, Any]:
        """Analyze sentiment per speaker.

        Args:
            diarization_json: Diarization data with speaker segments.
            language: Language code.
            llm_provider: LLM provider to use.

        Returns:
            Per-speaker sentiment analysis.
        """
        try:
            if not diarization_json or "speakers" not in diarization_json:
                return {}

            provider = get_llm_provider(llm_provider)
            speaker_sentiments = {}

            for speaker_id, data in diarization_json["speakers"].items():
                segments = data.get("segments", [])

                if not segments:
                    speaker_sentiments[speaker_id] = {
                        "overall_sentiment": 0,
                        "segment_count": 0,
                    }
                    continue

                # Analyze segments for this speaker
                analysis_segments = [
                    {
                        "text": s.get("text", ""),
                        "start_time": s.get("start_time", 0),
                        "end_time": s.get("end_time", 0),
                    }
                    for s in segments
                ]

                analyzed = await provider.analyze_sentiment(analysis_segments, language)

                scores = [s.get("score", 0) for s in analyzed]
                overall = sum(scores) / len(scores) if scores else 0

                speaker_sentiments[speaker_id] = {
                    "overall_sentiment": round(overall, 3),
                    "segment_count": len(segments),
                    "sentiment_trend": self._calculate_trend(scores),
                    "segments": analyzed,
                }

            return {
                "speakers": speaker_sentiments,
                "provider": provider.name,
            }

        except Exception as e:
            logger.error("speaker_sentiment_analysis_failed", error=str(e))
            raise

    def _calculate_trend(self, scores: list[float]) -> str:
        """Calculate sentiment trend from scores.

        Args:
            scores: List of sentiment scores.

        Returns:
            Trend label: "improving", "declining", or "stable".
        """
        if len(scores) < 2:
            return "stable"

        # Compare first half to second half
        mid = len(scores) // 2
        first_half_avg = sum(scores[:mid]) / mid if mid > 0 else 0
        second_half_avg = sum(scores[mid:]) / (len(scores) - mid) if len(scores) - mid > 0 else 0

        diff = second_half_avg - first_half_avg

        if diff > 0.2:
            return "improving"
        elif diff < -0.2:
            return "declining"
        else:
            return "stable"

    def generate_sentiment_timeline(
        self,
        sentiment_json: dict[str, Any],
        interval_seconds: float = 60.0,
    ) -> list[dict[str, Any]]:
        """Generate a sentiment timeline for visualization.

        Args:
            sentiment_json: Sentiment analysis results.
            interval_seconds: Time interval for aggregation.

        Returns:
            List of timeline points.
        """
        segments = sentiment_json.get("segments", [])

        if not segments:
            return []

        # Find time range
        max_time = max(s.get("end_time", 0) for s in segments)

        if max_time == 0:
            return []

        timeline = []
        current_time = 0

        while current_time < max_time:
            interval_end = current_time + interval_seconds

            # Get segments in this interval
            interval_segments = [
                s for s in segments
                if s.get("start_time", 0) >= current_time
                and s.get("start_time", 0) < interval_end
            ]

            if interval_segments:
                scores = [s.get("score", 0) for s in interval_segments]
                avg_score = sum(scores) / len(scores)

                # Determine dominant sentiment
                labels = [s.get("label", "neutral") for s in interval_segments]
                dominant = max(set(labels), key=labels.count)

                timeline.append({
                    "time": current_time,
                    "time_formatted": self._format_time(current_time),
                    "score": round(avg_score, 3),
                    "dominant_sentiment": dominant,
                    "segment_count": len(interval_segments),
                })

            current_time = interval_end

        return timeline

    def _format_time(self, seconds: float) -> str:
        """Format seconds as MM:SS."""
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes:02d}:{secs:02d}"


# Singleton instance
sentiment_service = SentimentService()
