"""Entity extraction service."""

from typing import Any

from app.core.logging import get_logger
from app.services.llm import get_llm_provider

logger = get_logger(__name__)


class EntityService:
    """Service for extracting named entities from transcriptions."""

    async def extract_entities(
        self,
        text: str,
        language: str = "pt-BR",
        llm_provider: str | None = None,
    ) -> dict[str, list[str]]:
        """Extract named entities from text.

        Args:
            text: Text to analyze.
            language: Language code.
            llm_provider: LLM provider to use.

        Returns:
            Dictionary of entity types and their values.
        """
        try:
            if not text or len(text.strip()) < 10:
                return self._empty_result()

            provider = get_llm_provider(llm_provider)
            entities = await provider.extract_entities(text, language)

            # Deduplicate and clean
            for key in entities:
                if isinstance(entities[key], list):
                    entities[key] = self._clean_entities(entities[key])

            return entities

        except Exception as e:
            logger.error("entity_extraction_failed", error=str(e))
            raise

    async def extract_from_transcript(
        self,
        transcript_json: dict[str, Any],
        language: str = "pt-BR",
        llm_provider: str | None = None,
    ) -> dict[str, Any]:
        """Extract entities from a transcript with context.

        Args:
            transcript_json: Transcript data.
            language: Language code.
            llm_provider: LLM provider to use.

        Returns:
            Entity extraction results with context.
        """
        try:
            # Get full text
            segments = transcript_json.get("segments", [])
            full_text = " ".join(s.get("text", "") for s in segments)

            if not full_text:
                return {"entities": self._empty_result(), "context": []}

            # Extract entities
            entities = await self.extract_entities(full_text, language, llm_provider)

            # Find context for each entity
            context = []
            for entity_type, entity_list in entities.items():
                for entity in entity_list:
                    # Find segments containing this entity
                    matching_segments = [
                        {
                            "text": s.get("text", ""),
                            "start_time": s.get("start_time", 0),
                            "end_time": s.get("end_time", 0),
                        }
                        for s in segments
                        if entity.lower() in s.get("text", "").lower()
                    ]

                    if matching_segments:
                        context.append({
                            "entity": entity,
                            "type": entity_type,
                            "mentions": len(matching_segments),
                            "first_mention": matching_segments[0],
                        })

            return {
                "entities": entities,
                "context": context,
                "summary": self._generate_summary(entities),
            }

        except Exception as e:
            logger.error("transcript_entity_extraction_failed", error=str(e))
            raise

    async def extract_from_diarization(
        self,
        diarization_json: dict[str, Any],
        language: str = "pt-BR",
        llm_provider: str | None = None,
    ) -> dict[str, Any]:
        """Extract entities per speaker.

        Args:
            diarization_json: Diarization data.
            language: Language code.
            llm_provider: LLM provider to use.

        Returns:
            Per-speaker entity extraction.
        """
        try:
            if not diarization_json or "speakers" not in diarization_json:
                return {}

            speaker_entities = {}

            for speaker_id, data in diarization_json["speakers"].items():
                segments = data.get("segments", [])
                speaker_text = " ".join(s.get("text", "") for s in segments)

                if speaker_text:
                    entities = await self.extract_entities(
                        speaker_text, language, llm_provider
                    )
                    speaker_entities[speaker_id] = {
                        "entities": entities,
                        "entity_count": sum(len(v) for v in entities.values()),
                    }
                else:
                    speaker_entities[speaker_id] = {
                        "entities": self._empty_result(),
                        "entity_count": 0,
                    }

            return {"speakers": speaker_entities}

        except Exception as e:
            logger.error("diarization_entity_extraction_failed", error=str(e))
            raise

    def _empty_result(self) -> dict[str, list[str]]:
        """Return empty entity result."""
        return {
            "names": [],
            "dates": [],
            "values": [],
            "organizations": [],
            "locations": [],
        }

    def _clean_entities(self, entities: list[str]) -> list[str]:
        """Clean and deduplicate entity list.

        Args:
            entities: List of entities.

        Returns:
            Cleaned list of unique entities.
        """
        if not entities:
            return []

        # Clean each entity
        cleaned = []
        seen = set()

        for entity in entities:
            if not isinstance(entity, str):
                continue

            # Clean whitespace and punctuation
            clean = entity.strip().strip(".,;:!?\"'")

            if not clean or len(clean) < 2:
                continue

            # Skip duplicates (case-insensitive)
            lower = clean.lower()
            if lower not in seen:
                seen.add(lower)
                cleaned.append(clean)

        return cleaned

    def _generate_summary(self, entities: dict[str, list[str]]) -> dict[str, Any]:
        """Generate entity summary statistics.

        Args:
            entities: Extracted entities.

        Returns:
            Summary statistics.
        """
        summary = {
            "total_entities": sum(len(v) for v in entities.values()),
            "by_type": {},
        }

        for entity_type, entity_list in entities.items():
            if entity_list:
                summary["by_type"][entity_type] = {
                    "count": len(entity_list),
                    "examples": entity_list[:3],  # First 3 examples
                }

        return summary

    def categorize_values(
        self,
        values: list[str],
    ) -> dict[str, list[str]]:
        """Categorize extracted values into subcategories.

        Args:
            values: List of extracted values.

        Returns:
            Categorized values.
        """
        categories = {
            "monetary": [],
            "percentages": [],
            "dates": [],
            "quantities": [],
            "other": [],
        }

        for value in values:
            value_lower = value.lower()

            # Check for monetary values
            if any(c in value_lower for c in ["$", "€", "r$", "usd", "brl", "eur"]):
                categories["monetary"].append(value)
            # Check for percentages
            elif "%" in value or "percent" in value_lower:
                categories["percentages"].append(value)
            # Check for dates
            elif any(
                m in value_lower
                for m in [
                    "jan", "feb", "mar", "apr", "may", "jun",
                    "jul", "aug", "sep", "oct", "nov", "dec",
                    "/", "-"
                ]
            ):
                categories["dates"].append(value)
            # Check for quantities
            elif any(q in value_lower for q in ["units", "items", "pieces", "hours", "days"]):
                categories["quantities"].append(value)
            else:
                categories["other"].append(value)

        return categories


# Singleton instance
entity_service = EntityService()
