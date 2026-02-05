"""Google Gemini LLM provider implementation."""

import json
import re
from typing import Any

import google.generativeai as genai

from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm.base import LLMProvider

logger = get_logger(__name__)


class GeminiProvider(LLMProvider):
    """Google Gemini LLM provider."""

    def __init__(self):
        """Initialize Gemini provider with lazy loading."""
        self._model = None
        self._configured = False

    def _ensure_configured(self):
        """Ensure Gemini is configured."""
        if not self._configured:
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._configured = True

    @property
    def model(self):
        """Lazy load the Gemini model."""
        if self._model is None:
            self._ensure_configured()
            self._model = genai.GenerativeModel(settings.GEMINI_MODEL)
        return self._model

    @property
    def name(self) -> str:
        return "gemini"

    async def generate_summary(
        self,
        text: str,
        style: str = "executive",
        language: str = "pt-BR",
    ) -> str:
        """Generate a summary using Gemini."""
        try:
            prompt = self._get_summary_prompt(style, language)
            full_prompt = f"{prompt}\n\nText to summarize:\n{text}"

            response = await self.model.generate_content_async(
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=1500,
                ),
            )

            return response.text
        except Exception as e:
            logger.error("gemini_summary_error", error=str(e), style=style)
            raise

    async def analyze_sentiment(
        self,
        segments: list[dict[str, Any]],
        language: str = "pt-BR",
    ) -> list[dict[str, Any]]:
        """Analyze sentiment using Gemini."""
        try:
            prompt = self._get_sentiment_prompt(language)

            # Format segments for analysis
            segments_text = "\n".join([
                f"[{s.get('start_time', 0)}-{s.get('end_time', 0)}]: {s.get('text', '')}"
                for s in segments
            ])

            full_prompt = f"{prompt}\n\nSegments:\n{segments_text}"

            response = await self.model.generate_content_async(
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=2000,
                ),
            )

            # Parse JSON from response
            result = self._parse_json_response(response.text)

            # Merge with original segments
            if isinstance(result, list):
                for i, segment in enumerate(segments):
                    if i < len(result):
                        segment["score"] = result[i].get("score", 0)
                        segment["label"] = result[i].get("label", "neutral")

            return segments
        except Exception as e:
            logger.error("gemini_sentiment_error", error=str(e))
            # Return segments with neutral sentiment on error
            for segment in segments:
                segment["score"] = 0
                segment["label"] = "neutral"
            return segments

    async def extract_entities(
        self,
        text: str,
        language: str = "pt-BR",
    ) -> dict[str, list[str]]:
        """Extract entities using Gemini."""
        try:
            prompt = self._get_entity_prompt(language)
            full_prompt = f"{prompt}\n\nText:\n{text}"

            response = await self.model.generate_content_async(
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=1000,
                ),
            )

            result = self._parse_json_response(response.text)

            # Ensure all required keys exist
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
            logger.error("gemini_entities_error", error=str(e))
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
        """Generate word frequency using Gemini."""
        try:
            prompt = f"""Analyze this text in {language} and return the top {max_words} most significant words
with their frequency counts. Exclude common stop words and focus on meaningful terms.
Return JSON format: {{"word1": count1, "word2": count2, ...}}

Text:
{text}"""

            response = await self.model.generate_content_async(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=1500,
                ),
            )

            result = self._parse_json_response(response.text)
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.error("gemini_word_freq_error", error=str(e))
            return {}

    async def health_check(self) -> bool:
        """Check if Gemini is available."""
        try:
            response = await self.model.generate_content_async(
                "Say 'OK' if you can read this.",
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=10,
                ),
            )
            return "ok" in response.text.lower()
        except Exception as e:
            logger.error("gemini_health_check_failed", error=str(e))
            return False

    def _parse_json_response(self, text: str) -> Any:
        """Parse JSON from LLM response text."""
        # Try to find JSON in the response
        json_match = re.search(r'\{[\s\S]*\}|\[[\s\S]*\]', text)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # Try parsing the whole text
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.warning("failed_to_parse_json", text=text[:200])
            return None
