"""Ollama LLM provider implementation for local SLMs."""

import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm.base import LLMProvider

logger = get_logger(__name__)


class OllamaProvider(LLMProvider):
    """Ollama LLM provider for local models (Llama, Mistral, etc.)."""

    def __init__(self, model: str | None = None):
        """Initialize Ollama provider.

        Args:
            model: Model name to use. Defaults to settings.OLLAMA_MODEL.
        """
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = httpx.Timeout(120.0, connect=10.0)

    @property
    def name(self) -> str:
        return f"ollama:{self.model}"

    async def _generate(self, prompt: str, system: str | None = None) -> str:
        """Generate a response from Ollama."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
            }

            if system:
                payload["system"] = system

            response = await client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            response.raise_for_status()

            data = response.json()
            return data.get("response", "")

    async def generate_summary(
        self,
        text: str,
        style: str = "executive",
        language: str = "pt-BR",
    ) -> str:
        """Generate a summary using Ollama."""
        try:
            system_prompt = self._get_summary_prompt(style, language)
            prompt = f"Text to summarize:\n{text}"

            return await self._generate(prompt, system_prompt)
        except Exception as e:
            logger.error("ollama_summary_error", error=str(e), style=style, model=self.model)
            raise

    async def analyze_sentiment(
        self,
        segments: list[dict[str, Any]],
        language: str = "pt-BR",
    ) -> list[dict[str, Any]]:
        """Analyze sentiment using Ollama."""
        try:
            system_prompt = self._get_sentiment_prompt(language)

            segments_text = "\n".join([
                f"[{s.get('start_time', 0)}-{s.get('end_time', 0)}]: {s.get('text', '')}"
                for s in segments
            ])

            prompt = f"Segments:\n{segments_text}\n\nRespond with JSON only."
            response = await self._generate(prompt, system_prompt)
            result = self._parse_json_response(response)

            if isinstance(result, list):
                for i, segment in enumerate(segments):
                    if i < len(result):
                        segment["score"] = result[i].get("score", 0)
                        segment["label"] = result[i].get("label", "neutral")

            return segments
        except Exception as e:
            logger.error("ollama_sentiment_error", error=str(e), model=self.model)
            for segment in segments:
                segment["score"] = 0
                segment["label"] = "neutral"
            return segments

    async def extract_entities(
        self,
        text: str,
        language: str = "pt-BR",
    ) -> dict[str, list[str]]:
        """Extract entities using Ollama."""
        try:
            system_prompt = self._get_entity_prompt(language)
            prompt = f"Text:\n{text}\n\nRespond with JSON only."

            response = await self._generate(prompt, system_prompt)
            result = self._parse_json_response(response)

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
            logger.error("ollama_entities_error", error=str(e), model=self.model)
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
        """Generate word frequency using Ollama."""
        try:
            system_prompt = f"""Analyze text and return the top {max_words} most significant words
with their frequency counts. Exclude common stop words and focus on meaningful terms.
Return only valid JSON format: {{"word1": count1, "word2": count2, ...}}"""

            prompt = f"Analyze this {language} text:\n{text}\n\nRespond with JSON only."
            response = await self._generate(prompt, system_prompt)
            result = self._parse_json_response(response)
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.error("ollama_word_freq_error", error=str(e), model=self.model)
            return {}

    async def health_check(self) -> bool:
        """Check if Ollama is available."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                # Check if Ollama is running
                response = await client.get(f"{self.base_url}/api/tags")
                if response.status_code != 200:
                    return False

                # Check if the model is available
                data = response.json()
                models = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
                return self.model in models
        except Exception as e:
            logger.error("ollama_health_check_failed", error=str(e), model=self.model)
            return False

    async def list_models(self) -> list[str]:
        """List available Ollama models."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()

                data = response.json()
                return [m.get("name", "") for m in data.get("models", [])]
        except Exception as e:
            logger.error("ollama_list_models_error", error=str(e))
            return []

    async def pull_model(self, model_name: str) -> bool:
        """Pull a model from Ollama registry."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(600.0)) as client:
                response = await client.post(
                    f"{self.base_url}/api/pull",
                    json={"name": model_name, "stream": False},
                )
                response.raise_for_status()
                return True
        except Exception as e:
            logger.error("ollama_pull_model_error", error=str(e), model=model_name)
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
