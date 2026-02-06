"""Tests for LLM provider factory."""

import pytest
from unittest.mock import patch, MagicMock

from app.services.llm.factory import LLMProviderFactory, get_llm_provider
from app.services.llm.base import LLMProvider


class TestLLMProviderFactory:
    def setup_method(self):
        """Clear cached instances before each test."""
        LLMProviderFactory._instances.clear()

    def test_list_providers(self):
        providers = LLMProviderFactory.list_providers()
        assert "gemini" in providers
        assert "openai" in providers
        assert "anthropic" in providers
        assert "ollama" in providers

    @patch("app.services.llm.factory.settings")
    def test_get_default_provider(self, mock_settings):
        mock_settings.LLM_PROVIDER.value = "gemini"
        mock_settings.GEMINI_API_KEY = "test-key"
        provider = LLMProviderFactory.get_provider()
        assert provider is not None
        assert provider.name == "gemini"

    def test_invalid_provider_raises(self):
        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            LLMProviderFactory.get_provider("invalid_provider")

    def test_register_custom_provider(self):
        class CustomProvider(LLMProvider):
            @property
            def name(self): return "custom"
            async def generate_summary(self, *a, **kw): return ""
            async def analyze_sentiment(self, *a, **kw): return []
            async def extract_entities(self, *a, **kw): return {}
            async def generate_word_frequency(self, *a, **kw): return {}

        LLMProviderFactory.register_provider("custom", CustomProvider)
        assert "custom" in LLMProviderFactory.list_providers()
        # Cleanup
        del LLMProviderFactory._providers["custom"]

    def test_provider_caching(self):
        LLMProviderFactory._instances.clear()
        p1 = LLMProviderFactory.get_provider("gemini")
        p2 = LLMProviderFactory.get_provider("gemini")
        assert p1 is p2

    def test_ollama_with_model(self):
        LLMProviderFactory._instances.clear()
        p1 = LLMProviderFactory.get_provider("ollama", ollama_model="llama3")
        p2 = LLMProviderFactory.get_provider("ollama", ollama_model="mistral")
        assert p1 is not p2


class TestGetLLMProvider:
    def test_convenience_function(self):
        LLMProviderFactory._instances.clear()
        provider = get_llm_provider("gemini")
        assert provider.name == "gemini"
