"""Anthropic Claude LLM provider implementation."""

import json
import re
from typing import Any

from anthropic import AsyncAnthropic

from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm.base import LLMProvider

logger = get_logger(__name__)


class AnthropicProvider(LLMProvider):
    """Anthropic Claude LLM provider."""

    def __init__(self):
        """Initialize Anthropic provider."""
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.ANTHROPIC_MODEL

    @property
    def name(self) -> str:
        return "anthropic"

    async def generate_summary(
        self,
        text: str,
        style: str = "executive",
        language: str = "pt-BR",
    ) -> str:
        """Generate a summary using Claude."""
        try:
            system_prompt = self._get_summary_prompt(style, language)

            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1500,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": f"Text to summarize:\n{text}"},
                ],
            )

            return response.content[0].text if response.content else ""
        except Exception as e:
            logger.error("anthropic_summary_error", error=str(e), style=style)
            raise

    async def analyze_sentiment(
        self,
        segments: list[dict[str, Any]],
        language: str = "pt-BR",
    ) -> list[dict[str, Any]]:
        """Analyze sentiment using Claude."""
        try:
            system_prompt = self._get_sentiment_prompt(language)

            segments_text = "\n".join([
                f"[{s.get('start_time', 0)}-{s.get('end_time', 0)}]: {s.get('text', '')}"
                for s in segments
            ])

            response = await self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": f"Segments:\n{segments_text}"},
                ],
            )

            content = response.content[0].text if response.content else "[]"
            result = self._parse_json_response(content)

            if isinstance(result, list):
                for i, segment in enumerate(segments):
                    if i < len(result):
                        segment["score"] = result[i].get("score", 0)
                        segment["label"] = result[i].get("label", "neutral")

            return segments
        except Exception as e:
            logger.error("anthropic_sentiment_error", error=str(e))
            for segment in segments:
                segment["score"] = 0
                segment["label"] = "neutral"
            return segments

    async def extract_entities(
        self,
        text: str,
        language: str = "pt-BR",
    ) -> dict[str, list[str]]:
        """Extract entities using Claude."""
        try:
            system_prompt = self._get_entity_prompt(language)

            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1000,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": f"Text:\n{text}"},
                ],
            )

            content = response.content[0].text if response.content else "{}"
            result = self._parse_json_response(content)

            default_result = {
                "names": [],
                "dates": [],
                "values": [],
                "organizations": [],
                "locations": [],
            }

            if isinstance(result, dict):
                default_result.update(result)

            return default_result
        except Exception as e:
            logger.error("anthropic_entities_error", error=str(e))
            return {
                "names": [],
                "dates": [],
                "values": [],
                "organizations": [],
                "locations": [],
            }

    async def generate_word_frequency(
        self,
        text: str,
        language: str = "pt-BR",
        max_words: int = 100,
    ) -> dict[str, int]:
        """Generate word frequency using Claude."""
        try:
            system_prompt = f"""Analyze text and return the top {max_words} most significant words
with their frequency counts. Exclude common stop words and focus on meaningful terms.
Return only valid JSON format: {{"word1": count1, "word2": count2, ...}}"""

            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1500,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": f"Analyze this {language} text:\n{text}"},
                ],
            )

            content = response.content[0].text if response.content else "{}"
            result = self._parse_json_response(content)
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.error("anthropic_word_freq_error", error=str(e))
            return {}

    async def health_check(self) -> bool:
        """Check if Claude is available."""
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=10,
                messages=[{"role": "user", "content": "Say OK"}],
            )
            return bool(response.content)
        except Exception as e:
            logger.error("anthropic_health_check_failed", error=str(e))
            return False

    def _parse_json_response(self, text: str) -> Any:
        """Parse JSON from LLM response text."""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            json_match = re.search(r'\{[\s\S]*\}|\[[\s\S]*\]', text)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
            logger.warning("failed_to_parse_json", text=text[:200])
            return None
