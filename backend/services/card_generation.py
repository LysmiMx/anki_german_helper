from __future__ import annotations

import json
import uuid
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import settings
from backend.domain.card_types import DEFAULT_CARD_TYPES, OPTIONAL_CARD_TYPES, _GOVERNMENT_CARD_TYPES
from backend.domain.models import GeneratedCard, GenerationJob, InputItem, ItemGenerationError
from backend.domain.stable_id import compute_stable_id
from backend.domain.statuses import CardReviewStatus, CardType, GenerationJobStatus
from backend.repositories.card_repository import CardRepository
from backend.services.card_validation import validate_llm_response
from backend.services.llm_mock_provider import MockLLMProvider


class LLMProvider(Protocol):
    async def generate(self, word: str, word_type: str | None, context: str | None = None) -> dict[str, Any]: ...


def _build_default_provider() -> LLMProvider:
    if settings.llm_provider == "openai":
        from backend.services.llm_openai_provider import OpenAILLMProvider
        return OpenAILLMProvider()
    return MockLLMProvider()


def _provider_source_label(provider: LLMProvider) -> str:
    """Return a source label that identifies the actual provider and model used.

    - Real OpenAI provider → "openai:<model>"
    - Mock provider → "mock"
    - Unknown → "unknown"
    """
    provider_type = type(provider).__name__
    if provider_type == "OpenAILLMProvider":
        # Access the model attribute set in __init__
        model = getattr(provider, "_model", "unknown")
        return f"openai:{model}"
    if provider_type == "MockLLMProvider":
        return "mock"
    return f"{provider_type.lower()}"


class CardGenerationService:
    def __init__(
        self,
        db: AsyncSession,
        llm_provider: LLMProvider | None = None,
        enabled_card_types: set[str] | None = None,
    ) -> None:
        self.db = db
        self.llm_provider = llm_provider or _build_default_provider()
        self._source_label = _provider_source_label(self.llm_provider)
        self.cards = CardRepository(db)
        # None → use defaults only. Pass an explicit set to enable optional types.
        self._enabled_card_types: set[str] | None = enabled_card_types

    def _is_card_type_enabled(self, card_type: str, word_type: str) -> bool:
        """Return True if this card_type should be saved in the current generation context."""
        # Determine which optional types exist for this word_type
        optional = set(OPTIONAL_CARD_TYPES.get(word_type, []))
        if card_type not in optional:
            # Default card type — always enabled
            return True
        # Optional card type: only if explicitly included
        if self._enabled_card_types is not None and card_type in self._enabled_card_types:
            return True
        return False

    @staticmethod
    def _apply_density_limit(cards: list[dict[str, object]], max_cards: int = 2) -> list[dict[str, object]]:
        """Enforce per-item card density cap.

        Rules:
        - At most ``max_cards`` cards per input item.
        - At most one ``noun_collocation`` card (the first one is kept).
        Cards are assumed to be already filtered by type-enable rules.
        """
        result: list[dict[str, object]] = []
        seen_noun_collocation = False
        for card in cards:
            if len(result) >= max_cards:
                break
            card_type = card.get("card_type")
            if card_type == CardType.NOUN_COLLOCATION.value:
                if seen_noun_collocation:
                    continue
                seen_noun_collocation = True
            result.append(card)
        return result

    @staticmethod
    def _apply_sense_pattern_limit(
        cards: list[dict[str, object]],
        context: str | None = None,
        max_patterns: int = 2,
    ) -> list[dict[str, object]]:
        """Limit governed verb/adjective cards by sense-pattern.

        A sense-pattern is the governed preposition + case pair. For each selected
        pattern, keep one rection card and one production card. Other card families
        pass through unchanged.
        """
        rection_types = {CardType.VERB_REKTION.value, CardType.ADJ_REKTION.value}
        production_types = {CardType.VERB_PRODUCTION.value, CardType.ADJ_PRODUCTION.value}
        governed_types = set(_GOVERNMENT_CARD_TYPES) | production_types

        passthrough: list[dict[str, object]] = []
        grouped: dict[tuple[str, str], list[dict[str, object]]] = {}
        pattern_order: list[tuple[str, str]] = []

        for card in cards:
            card_type = card.get("card_type")
            preposition = card.get("preposition")
            case = card.get("case")
            if card_type not in governed_types or not preposition or not case:
                passthrough.append(card)
                continue

            key = (str(preposition).strip().lower(), str(case).strip())
            if key not in grouped:
                grouped[key] = []
                pattern_order.append(key)
            grouped[key].append(card)

        selected_patterns = pattern_order[:max_patterns]
        if context:
            context_lower = context.lower()
            matching_patterns = [
                key for key in pattern_order
                if key[0] and key[0] in context_lower
            ]
            if len(matching_patterns) == 1:
                selected_patterns = matching_patterns

        selected_cards: list[dict[str, object]] = []
        for key in selected_patterns:
            seen_rection = False
            seen_production = False
            seen_other_types: set[str] = set()
            for card in grouped[key]:
                card_type = card.get("card_type")
                if card_type in rection_types:
                    if seen_rection:
                        continue
                    selected_cards.append(card)
                    seen_rection = True
                elif card_type in production_types:
                    if seen_production:
                        continue
                    selected_cards.append(card)
                    seen_production = True
                elif isinstance(card_type, str) and card_type not in seen_other_types:
                    selected_cards.append(card)
                    seen_other_types.add(card_type)

        return passthrough + selected_cards

    async def generate_for_session(self, session_id: str, input_items: list[InputItem]) -> GenerationJob:
        job = GenerationJob(
            id=str(uuid.uuid4()),
            session_id=session_id,
            status=GenerationJobStatus.QUEUED.value,
            total_items=len(input_items),
            processed_items=0,
            error_count=0,
        )
        await self.cards.add_generation_job(job)
        await self.db.flush()

        return await self.process_job(job, input_items)

    async def create_job(self, session_id: str, input_items: list[InputItem]) -> GenerationJob:
        job = GenerationJob(
            id=str(uuid.uuid4()),
            session_id=session_id,
            status=GenerationJobStatus.QUEUED.value,
            total_items=len(input_items),
            processed_items=0,
            error_count=0,
        )
        await self.cards.add_generation_job(job)
        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def process_job(self, job: GenerationJob, input_items: list[InputItem]) -> GenerationJob:
        if not input_items:
            job.status = GenerationJobStatus.FAILED.value
            await self.db.commit()
            await self.db.refresh(job)
            return job

        job.status = GenerationJobStatus.PROCESSING.value
        success_count = 0

        for item in input_items:
            try:
                response = await self.llm_provider.generate(item.word, item.word_type_override, item.context)
                valid_cards, errors = validate_llm_response(response)
                if errors:
                    await self._record_error(job, item, "validation_error", "; ".join(errors), response)
                word_type = response.get("detected_word_type", item.word_type_override or "")
                enabled_cards = [
                    card_data for card_data in valid_cards
                    if self._is_card_type_enabled(card_data["card_type"], word_type)
                ]
                governed_word_types = {
                    "verb_with_government",
                    "adjective_with_government",
                }
                if word_type in governed_word_types:
                    density_capped_cards = self._apply_sense_pattern_limit(enabled_cards, context=item.context)
                # Density cap applies only in default mode (no explicit optional types enabled).
                elif self._enabled_card_types is None:
                    density_capped_cards = self._apply_density_limit(enabled_cards)
                else:
                    density_capped_cards = enabled_cards
                for card_data in density_capped_cards:
                    stable_id = compute_stable_id(
                        card_type=card_data["card_type"],
                        lemma=response["lemma"],
                        preposition=card_data.get("preposition"),
                        case=card_data.get("case"),
                        article=card_data.get("article"),
                        plural=card_data.get("plural"),
                        collocation_slug=card_data.get("collocation_slug"),
                        source_sentence_ru=card_data.get("source_sentence_ru"),
                        target_sentence_de=card_data.get("target_sentence_de"),
                        collocation_text=card_data.get("collocation_text"),
                    )
                    saved = await self.cards.add_generated_card(
                        GeneratedCard(
                            id=str(uuid.uuid4()),
                            session_id=job.session_id,
                            input_item_id=item.id,
                            stable_id=stable_id,
                            card_type=card_data["card_type"],
                            preposition=card_data.get("preposition"),
                            case=card_data.get("case"),
                            front=card_data["front"],
                            back=card_data["back"],
                            review_status=CardReviewStatus.NEEDS_REVIEW.value,
                            source=self._source_label,
                            tags=["german-anki-helper", card_data["card_type"].replace("_", "-")],
                            sense_hint=card_data.get("sense_hint"),
                            meaning_hint_ru=card_data.get("meaning_hint_ru"),
                        )
                    )
                    if saved is None:
                        await self._record_error(job, item, "duplicate_skipped", f"duplicate skipped: {stable_id}", None)
                if valid_cards:
                    success_count += 1
            except Exception as exc:  # noqa: BLE001 - per-item isolation is required for batch generation
                await self._record_error(job, item, "generation_error", str(exc), None)
            finally:
                job.processed_items += 1

        if success_count == len(input_items):
            job.status = GenerationJobStatus.COMPLETED.value
        elif success_count > 0:
            job.status = GenerationJobStatus.COMPLETED_WITH_ERRORS.value
        else:
            job.status = GenerationJobStatus.FAILED.value

        await self.db.commit()
        await self.db.refresh(job)
        return job

    async def _record_error(
        self,
        job: GenerationJob,
        item: InputItem,
        error_type: str,
        error_message: str,
        raw_output: dict[str, Any] | None,
    ) -> None:
        job.error_count += 1
        await self.cards.add_item_error(
            ItemGenerationError(
                id=str(uuid.uuid4()),
                job_id=job.id,
                input_item_id=item.id,
                error_type=error_type,
                error_message=error_message,
                raw_llm_output=json.dumps(raw_output, ensure_ascii=False) if raw_output is not None else None,
            )
        )


async def generate_for_session_in_new_session(session_id: str, input_item_ids: list[str]) -> None:
    engine = create_async_engine(settings.database_url, echo=False)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        items = [item for item_id in input_item_ids if (item := await db.get(InputItem, item_id)) is not None]
        service = CardGenerationService(db=db)
        await service.generate_for_session(session_id, items)
    await engine.dispose()


async def process_job_in_new_session(job_id: str, input_item_ids: list[str]) -> None:
    engine = create_async_engine(settings.database_url, echo=False)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        job = await db.get(GenerationJob, job_id)
        if job is None:
            await engine.dispose()
            return
        items = [item for item_id in input_item_ids if (item := await db.get(InputItem, item_id)) is not None]
        service = CardGenerationService(db=db)
        await service.process_job(job, items)
    await engine.dispose()
