"""Tests for entity extraction service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.entities import EntityService, entity_service


class TestEmptyResult:
    def test_returns_all_categories(self):
        service = EntityService()
        result = service._empty_result()
        assert "names" in result
        assert "dates" in result
        assert "values" in result
        assert "organizations" in result
        assert "locations" in result
        for v in result.values():
            assert v == []


class TestCleanEntities:
    def test_deduplicates(self):
        service = EntityService()
        result = service._clean_entities(["John", "john", "JOHN"])
        assert len(result) == 1

    def test_removes_short_entities(self):
        service = EntityService()
        result = service._clean_entities(["A", "", "OK"])
        assert result == ["OK"]

    def test_strips_punctuation(self):
        service = EntityService()
        result = service._clean_entities(["John.", "Mary,", "Bob;"])
        assert result == ["John", "Mary", "Bob"]

    def test_handles_non_strings(self):
        service = EntityService()
        result = service._clean_entities([123, None, "Valid"])
        assert result == ["Valid"]

    def test_empty_list(self):
        service = EntityService()
        assert service._clean_entities([]) == []

    def test_none_input(self):
        service = EntityService()
        assert service._clean_entities(None) == []


class TestGenerateSummary:
    def test_with_entities(self):
        service = EntityService()
        result = service._generate_summary({
            "names": ["John", "Mary"],
            "dates": ["2024-01-01"],
            "values": [],
        })
        assert result["total_entities"] == 3
        assert "names" in result["by_type"]
        assert "dates" in result["by_type"]
        assert "values" not in result["by_type"]  # Empty list excluded

    def test_empty_entities(self):
        service = EntityService()
        result = service._generate_summary({"names": [], "dates": []})
        assert result["total_entities"] == 0


class TestCategorizeValues:
    def test_monetary(self):
        service = EntityService()
        result = service.categorize_values(["$100", "R$50", "500 USD"])
        assert len(result["monetary"]) == 3

    def test_percentages(self):
        service = EntityService()
        result = service.categorize_values(["50%", "30 percent"])
        assert len(result["percentages"]) == 2

    def test_dates(self):
        service = EntityService()
        result = service.categorize_values(["Jan 2024", "2024/01/01"])
        assert len(result["dates"]) == 2

    def test_quantities(self):
        service = EntityService()
        result = service.categorize_values(["10 units", "5 items"])
        assert len(result["quantities"]) == 2

    def test_other(self):
        service = EntityService()
        result = service.categorize_values(["something"])
        assert len(result["other"]) == 1


class TestExtractEntities:
    @pytest.mark.asyncio
    async def test_short_text_returns_empty(self):
        service = EntityService()
        result = await service.extract_entities("Hi")
        assert result == service._empty_result()

    @pytest.mark.asyncio
    async def test_empty_text_returns_empty(self):
        service = EntityService()
        result = await service.extract_entities("")
        assert result == service._empty_result()

    @pytest.mark.asyncio
    @patch("app.services.entities.get_llm_provider")
    async def test_extract_success(self, mock_get_provider):
        mock_provider = MagicMock()
        mock_provider.extract_entities = AsyncMock(return_value={
            "names": ["John Doe"],
            "dates": ["2024-01-01"],
            "values": ["$100"],
            "organizations": ["Acme Corp"],
            "locations": ["New York"],
        })
        mock_get_provider.return_value = mock_provider

        service = EntityService()
        result = await service.extract_entities("John Doe from Acme Corp in New York on 2024-01-01 paid $100")
        assert "John Doe" in result["names"]
        assert "Acme Corp" in result["organizations"]


class TestExtractFromTranscript:
    @pytest.mark.asyncio
    async def test_empty_segments(self):
        service = EntityService()
        result = await service.extract_from_transcript({"segments": []})
        assert result["entities"] == service._empty_result()
        assert result["context"] == []

    @pytest.mark.asyncio
    @patch("app.services.entities.get_llm_provider")
    async def test_with_segments(self, mock_get_provider):
        mock_provider = MagicMock()
        mock_provider.extract_entities = AsyncMock(return_value={
            "names": ["Alice"],
            "dates": [],
            "values": [],
            "organizations": [],
            "locations": [],
        })
        mock_get_provider.return_value = mock_provider

        service = EntityService()
        result = await service.extract_from_transcript({
            "segments": [{"text": "Hello Alice, nice to meet you", "start_time": 0, "end_time": 5}]
        })
        assert "entities" in result
        assert "context" in result
        assert "summary" in result


class TestExtractFromDiarization:
    @pytest.mark.asyncio
    async def test_empty_diarization(self):
        service = EntityService()
        result = await service.extract_from_diarization({})
        assert result == {}

    @pytest.mark.asyncio
    async def test_no_speakers(self):
        service = EntityService()
        result = await service.extract_from_diarization({"other": "data"})
        assert result == {}
