"""Abstract base class for LLM providers."""

from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Abstract base class for LLM providers.

    All LLM providers must implement these methods to be used
    for text analysis, summarization, and entity extraction.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the provider name."""
        ...

    @abstractmethod
    async def generate_summary(
        self,
        text: str,
        style: str = "executive",
        language: str = "pt-BR",
    ) -> str:
        """Generate a summary of the text.

        Args:
            text: The text to summarize.
            style: Summary style - "executive", "technical", or "commercial".
            language: Output language code.

        Returns:
            The generated summary.
        """
        ...

    @abstractmethod
    async def analyze_sentiment(
        self,
        segments: list[dict[str, Any]],
        language: str = "pt-BR",
    ) -> list[dict[str, Any]]:
        """Analyze sentiment for text segments.

        Args:
            segments: List of segments with 'text', 'start_time', 'end_time'.
            language: Input language code.

        Returns:
            List of segments with added 'score' (-1 to 1) and 'label'.
        """
        ...

    @abstractmethod
    async def extract_entities(
        self,
        text: str,
        language: str = "pt-BR",
    ) -> dict[str, list[str]]:
        """Extract named entities from text.

        Args:
            text: The text to extract entities from.
            language: Input language code.

        Returns:
            Dictionary with entity types as keys and lists of entities as values.
            Keys: names, dates, values, organizations, locations
        """
        ...

    @abstractmethod
    async def generate_word_frequency(
        self,
        text: str,
        language: str = "pt-BR",
        max_words: int = 100,
    ) -> dict[str, int]:
        """Generate word frequency for word cloud.

        Args:
            text: The text to analyze.
            language: Input language code.
            max_words: Maximum number of words to return.

        Returns:
            Dictionary with words as keys and frequencies as values.
        """
        ...

    async def health_check(self) -> bool:
        """Check if the provider is available.

        Returns:
            True if the provider is available, False otherwise.
        """
        return True

    def _get_summary_prompt(self, style: str, language: str) -> str:
        """Get the summary prompt based on style."""
        prompts = {
            "executive": f"""Generate an executive summary in {language}. Focus on:
- Key decisions and outcomes
- Action items and next steps
- Important dates and deadlines
- Critical business insights
Keep it concise (3-5 paragraphs).""",
            "technical": f"""Generate a technical summary in {language}. Focus on:
- Technical details and specifications
- Implementation notes
- Technical challenges discussed
- Solutions proposed
Include relevant technical terminology.""",
            "commercial": f"""Generate a commercial/sales summary in {language}. Focus on:
- Customer needs and pain points
- Product/service opportunities
- Pricing discussions
- Next steps in sales process
- Competitor mentions
Format for CRM entry.""",
        }
        return prompts.get(style, prompts["executive"])

    def _get_sentiment_prompt(self, language: str) -> str:
        """Get the sentiment analysis prompt."""
        return f"""Analyze the sentiment of each text segment. For each segment:
1. Assign a score from -1 (very negative) to 1 (very positive)
2. Assign a label: "positive", "negative", or "neutral"

Consider cultural context for {language} speakers.
Return JSON format: [{{"start_time": X, "end_time": Y, "score": Z, "label": "L"}}]"""

    def _get_entity_prompt(self, language: str) -> str:
        """Get the entity extraction prompt."""
        return f"""Extract named entities from the text in {language}. Identify:
- names: Person names
- dates: Dates, times, deadlines
- values: Monetary values, percentages, quantities
- organizations: Company names, institutions
- locations: Places, addresses

Return JSON format: {{"names": [], "dates": [], "values": [], "organizations": [], "locations": []}}"""
