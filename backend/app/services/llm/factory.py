"""LLM Provider factory for selecting and creating providers."""

from typing import Dict, Type

from app.core.config import LLMProvider as LLMProviderEnum, settings
from app.core.logging import get_logger
from app.services.llm.base import LLMProvider
from app.services.llm.gemini import GeminiProvider
from app.services.llm.openai import OpenAIProvider
from app.services.llm.anthropic import AnthropicProvider
from app.services.llm.ollama import OllamaProvider

logger = get_logger(__name__)


class LLMProviderFactory:
    """Factory for creating LLM provider instances."""

    _providers: Dict[str, Type[LLMProvider]] = {
        "gemini": GeminiProvider,
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
        "ollama": OllamaProvider,
    }

    _instances: Dict[str, LLMProvider] = {}

    @classmethod
    def get_provider(
        cls,
        provider_name: str | None = None,
        ollama_model: str | None = None,
    ) -> LLMProvider:
        """Get an LLM provider instance.

        Args:
            provider_name: Provider name. Defaults to settings.LLM_PROVIDER.
            ollama_model: Model name for Ollama. Defaults to settings.OLLAMA_MODEL.

        Returns:
            LLM provider instance.

        Raises:
            ValueError: If the provider is not supported.
        """
        if provider_name is None:
            provider_name = settings.LLM_PROVIDER.value

        provider_name = provider_name.lower()

        if provider_name not in cls._providers:
            raise ValueError(
                f"Unsupported LLM provider: {provider_name}. "
                f"Supported providers: {list(cls._providers.keys())}"
            )

        # Create cache key
        cache_key = provider_name
        if provider_name == "ollama" and ollama_model:
            cache_key = f"ollama:{ollama_model}"

        # Return cached instance or create new one
        if cache_key not in cls._instances:
            provider_class = cls._providers[provider_name]

            if provider_name == "ollama":
                cls._instances[cache_key] = provider_class(model=ollama_model)
            else:
                cls._instances[cache_key] = provider_class()

            logger.info("llm_provider_created", provider=cache_key)

        return cls._instances[cache_key]

    @classmethod
    def register_provider(cls, name: str, provider_class: Type[LLMProvider]) -> None:
        """Register a custom LLM provider.

        Args:
            name: Provider name.
            provider_class: Provider class implementing LLMProvider.
        """
        cls._providers[name.lower()] = provider_class
        logger.info("llm_provider_registered", provider=name)

    @classmethod
    def list_providers(cls) -> list[str]:
        """List available provider names."""
        return list(cls._providers.keys())

    @classmethod
    async def health_check_all(cls) -> Dict[str, bool]:
        """Check health of all configured providers.

        Returns:
            Dictionary with provider names as keys and health status as values.
        """
        results = {}

        for provider_name in cls._providers.keys():
            try:
                # Skip providers without API keys configured
                if provider_name == "gemini" and not settings.GEMINI_API_KEY:
                    results[provider_name] = False
                    continue
                if provider_name == "openai" and not settings.OPENAI_API_KEY:
                    results[provider_name] = False
                    continue
                if provider_name == "anthropic" and not settings.ANTHROPIC_API_KEY:
                    results[provider_name] = False
                    continue

                provider = cls.get_provider(provider_name)
                results[provider_name] = await provider.health_check()
            except Exception as e:
                logger.error("health_check_error", provider=provider_name, error=str(e))
                results[provider_name] = False

        return results


def get_llm_provider(
    provider_name: str | None = None,
    ollama_model: str | None = None,
) -> LLMProvider:
    """Convenience function to get an LLM provider.

    Args:
        provider_name: Provider name. Defaults to settings.LLM_PROVIDER.
        ollama_model: Model name for Ollama. Defaults to settings.OLLAMA_MODEL.

    Returns:
        LLM provider instance.
    """
    return LLMProviderFactory.get_provider(provider_name, ollama_model)
