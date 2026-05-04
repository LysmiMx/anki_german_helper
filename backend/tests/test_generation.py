import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.card_types import validate_card_output
from backend.domain.models import Base, GeneratedCard, InputItem, ItemGenerationError
from backend.domain.models import Session as SessionModel
from backend.services.card_generation import CardGenerationService
from backend.services.llm_mock_provider import MockLLMProvider


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def db_session(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session


async def get_cards_for_word(word: str, context: str | None = None, db_session=None):
    """Generate cards for a single word using the mock provider."""
    assert db_session is not None, "db_session is required for get_cards_for_word"

    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word=word,
        word_type_override="verb_with_government",
        context=context,
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    return cards


@pytest.mark.asyncio
async def test_warten_generates_needs_review_card(db_session) -> None:
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="warten",
        word_type_override="verb_with_government",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) >= 1
    assert all(card.review_status == "needs_review" for card in cards)
    assert cards[0].stable_id == "de_verb_rektion_warten_auf_akk"
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "word, expected_cards",
    [
        (
            "bestehen",
            [
                {"preposition": "aus", "sense_hint": "to consist of sth", "meaning_hint_ru": "состоять из чего-либо"},
                {"preposition": "auf", "sense_hint": "to insist on sth", "meaning_hint_ru": "настаивать на чём-либо"},
            ],
        ),
        (
            "sich freuen",
            [
                {"preposition": "auf", "meaning_hint_ru": "радоваться чему-либо предстоящему"},
                {"preposition": "über", "meaning_hint_ru": "радоваться чему-либо случившемуся"},
            ],
        ),
        (
            "denken",
            [
                {"preposition": "an", "meaning_hint_ru": "думать о ком-либо/чём-либо"},
                {"preposition": "über", "meaning_hint_ru": "размышлять о чём-либо"},
            ],
        ),
    ],
    ids=["bestehen", "sich_freuen", "denken"],
)
async def test_governance_sense_patterns_use_distinct_hints(db_session, word, expected_cards) -> None:
    cards = await get_cards_for_word(word, db_session=db_session)

    assert len(cards) >= len(expected_cards), f"Expected at least {len(expected_cards)} cards for {word}, got {[c.card_type for c in cards]}"

    rektion_cards = [c for c in cards if c.card_type == "verb_rektion"]
    for expected in expected_cards:
        card = next((c for c in rektion_cards if c.preposition == expected["preposition"]), None)
        assert card is not None, f"Missing {word} pattern {expected['preposition']}: {[c.preposition for c in rektion_cards]}"
        if "sense_hint" in expected:
            assert card.sense_hint == expected["sense_hint"]
        assert card.meaning_hint_ru == expected["meaning_hint_ru"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "word, forbidden_preposition",
    [
        ("bestehen", "aus"),
        ("sich freuen", "auf"),
        ("denken", "an"),
    ],
    ids=["bestehen_front", "sich_freuen_front", "denken_front"],
)
async def test_governance_fronts_include_meaning_hint_not_generic_placeholder(db_session, word, forbidden_preposition) -> None:
    cards = await get_cards_for_word(word, db_session=db_session)
    rektion_cards = [c for c in cards if c.card_type == "verb_rektion"]

    assert rektion_cards, f"Expected verb_rektion cards for {word}"
    assert any(forbidden_preposition in c.back for c in rektion_cards)
    assert all("welcher Kasus?" not in c.front or c.front != f"{word} ___ + welcher Kasus?" for c in rektion_cards)
    assert any(
        (c.meaning_hint_ru and c.meaning_hint_ru in c.front) or (c.sense_hint and c.sense_hint in c.front)
        for c in rektion_cards
    ), (
        f"Expected {word} front to include a meaning hint, got {[c.front for c in rektion_cards]}"
    )


@pytest.mark.asyncio
async def test_mitteilen_does_not_generate_mit_dative_rektion(db_session) -> None:
    cards = await get_cards_for_word("mitteilen", db_session=db_session)

    # "mit" is the separable prefix of "mitteilen", not a governed preposition.
    # A verb_rektion card with preposition "mit" must never be generated.
    assert not any(
        c.card_type == "verb_rektion" and "mit + " in (c.back or "").lower()
        for c in cards
    ), (
        f"Unexpected mit+case rektion card for mitteilen: {[(c.card_type, c.front, c.back) for c in cards]}"
    )


@pytest.mark.asyncio
async def test_llm_stable_id_not_authoritative(db_session) -> None:
    class EvilMockProvider:
        async def generate(self, word, word_type, context=None):
            del word_type, context
            return {
                "input_word": word,
                "detected_word_type": "verb_with_government",
                "lemma": word,
                "cards": [
                    {
                        "card_type": "verb_rektion",
                        "preposition": "auf",
                        "case": "Akkusativ",
                        "front": f"{word} ___ + welcher Kasus?",
                        "back": f"{word} auf + Akkusativ",
                        "front_text": f"{word} ___ + welcher Kasus?",
                        "back_text": f"{word} auf + Akkusativ",
                        "stable_id": "EVIL_INJECTED_ID",
                    }
                ],
            }

    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="warten",
        word_type_override="verb_with_government",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=EvilMockProvider())
    job = await service.generate_for_session(session.id, [item])

    errors = (await db_session.execute(select(ItemGenerationError).where(ItemGenerationError.job_id == job.id))).scalars().all()
    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(errors) >= 1
    assert any("stable_id" in error.error_message for error in errors)
    assert all(card.stable_id != "EVIL_INJECTED_ID" for card in cards)


@pytest.mark.asyncio
async def test_sich_gewoehnen_default_mode_generates_only_default_card_types(db_session) -> None:
    """In default mode, only verb_rektion and verb_production are generated for verb_with_government."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb_with_government",
        context="Ich gewöhne mich langsam an das neue Leben.",
    )
    db_session.add(item)
    await db_session.flush()

    # Default mode: no enabled_card_types override
    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    card_types = {c.card_type for c in cards}

    assert card_types == {"verb_rektion", "verb_production"}, (
        f"Expected exactly {{verb_rektion, verb_production}}, got {card_types}"
    )
    assert "verb_wo_question" not in card_types
    assert "verb_da_word" not in card_types
    assert all(c.review_status == "needs_review" for c in cards)
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_sich_gewoehnen_extended_mode_includes_optional_card_types(db_session) -> None:
    """When optional types are explicitly enabled, wo-question and da-word are included."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb_with_government",
        context="Ich gewöhne mich langsam an das neue Leben.",
    )
    db_session.add(item)
    await db_session.flush()

    # Extended mode: explicitly enable optional types
    service = CardGenerationService(
        db=db_session,
        llm_provider=MockLLMProvider(),
        enabled_card_types={"verb_wo_question", "verb_da_word"},
    )
    job = await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    card_types = {c.card_type for c in cards}

    assert "verb_wo_question" in card_types, f"Expected verb_wo_question, got {card_types}"
    assert "verb_da_word" in card_types, f"Expected verb_da_word, got {card_types}"
    assert "verb_rektion" in card_types
    assert "verb_production" in card_types
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_sich_gewoehnen_verb_rektion_fields(db_session) -> None:
    """Verify the stable_id and front/back content of the verb_rektion card."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb_with_government",
        context="Ich gewöhne mich langsam an das neue Leben.",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()

    rektion = next(c for c in cards if c.card_type == "verb_rektion")
    assert rektion.stable_id == "de_verb_rektion_sich_gewoehnen_an_akk"
    assert "sich gewöhnen ___ + welcher Kasus?" in rektion.front
    assert "an + Akkusativ" in rektion.back
    assert "Ich gewöhne mich langsam an das neue Leben." in rektion.back


@pytest.mark.asyncio
async def test_sich_gewoehnen_production_preserves_langsam(db_session) -> None:
    """verb_production back must not drop context modifiers like 'langsam'."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb_with_government",
        context="Ich gewöhne mich langsam an das neue Leben.",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()

    production = next(c for c in cards if c.card_type == "verb_production")
    assert "langsam" in production.back, f"verb_production back dropped 'langsam': {production.back!r}"


@pytest.mark.asyncio
async def test_malformed_card_does_not_block_valid_cards(db_session) -> None:
    """A malformed optional card in the batch must not prevent valid cards from entering review."""

    class MixedMockProvider:
        async def generate(self, word, word_type, context=None):
            del word_type, context
            return {
                "input_word": word,
                "detected_word_type": "verb_with_government",
                "lemma": "sich gewöhnen",
                "cards": [
                        {
                            # Valid verb_rektion
                            "card_type": "verb_rektion",
                            "preposition": "an",
                            "case": "Akkusativ",
                            "sense_hint": "to get used to sth",
                            "meaning_hint_ru": "привыкать к чему-либо",
                            "object_reference_type": "thing",
                            "source_sentence_ru": None,
                            "target_sentence_de": "Ich gewöhne mich langsam an das neue Leben.",
                            "front_text": "sich gewöhnen (привыкать к чему-либо) ___ + welcher Kasus?",
                            "back_text": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
                            "front": "sich gewöhnen (привыкать к чему-либо) ___ + welcher Kasus?",
                            "back": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
                            "warnings": [],
                            "confidence": 0.95,
                        },
                    {
                        # Malformed: wo_question with person reference — should be rejected by validation
                        "card_type": "verb_wo_question",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "object_reference_type": "person",  # invalid for wo_question
                        "source_sentence_ru": "К кому ты привыкаешь?",
                        "target_sentence_de": "An wen gewöhnst du dich?",
                        "front_text": "How do you ask:\nК кому ты привыкаешь?",
                        "back_text": "An wen gewöhnst du dich?",
                        "front": "How do you ask:\nК кому ты привыкаешь?",
                        "back": "An wen gewöhnst du dich?",
                        "warnings": [],
                        "confidence": 0.80,
                    },
                ],
            }

    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb_with_government",
    )
    db_session.add(item)
    await db_session.flush()

    # Run in extended mode so the wo_question is not filtered by density rules —
    # it must be rejected by content validation (person reference), not by the filter.
    service = CardGenerationService(
        db=db_session,
        llm_provider=MixedMockProvider(),
        enabled_card_types={"verb_wo_question", "verb_da_word"},
    )
    job = await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    errors = (
        await db_session.execute(select(ItemGenerationError).where(ItemGenerationError.job_id == job.id))
    ).scalars().all()

    # The valid verb_rektion card must be saved
    assert any(c.card_type == "verb_rektion" for c in cards)
    # The malformed wo_question must NOT be saved
    assert all(c.card_type != "verb_wo_question" for c in cards)
    # Errors must record the rejection
    assert len(errors) >= 1
    # Job succeeded (at least one valid card)
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_partial_batch_failure(db_session) -> None:
    class PartialMockProvider:
        def __init__(self) -> None:
            self.call_count = 0

        async def generate(self, word, word_type, context=None):
            del word_type, context
            self.call_count += 1
            if self.call_count == 1:
                return {
                    "input_word": word,
                    "detected_word_type": "verb_with_government",
                    "lemma": word,
                    "cards": [
                        {
                            "card_type": "verb_rektion",
                            "preposition": "auf",
                            "case": "Akkusativ",
                            "sense_hint": "to wait for",
                            "meaning_hint_ru": "ждать чего-либо",
                            "front": f"{word} (ждать чего-либо) ___ + welcher Kasus?",
                            "back": f"{word} auf + Akkusativ",
                            "front_text": f"{word} (ждать чего-либо) ___ + welcher Kasus?",
                            "back_text": f"{word} auf + Akkusativ",
                        }
                    ],
                }
            return {"malformed": True}

    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item1 = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="warten",
        word_type_override="verb_with_government",
    )
    item2 = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="MALFORMED",
        word_type_override="verb_with_government",
    )
    db_session.add_all([item1, item2])
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=PartialMockProvider())
    job = await service.generate_for_session(session.id, [item1, item2])

    assert job.status == "completed_with_errors"

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) == 1
    assert cards[0].review_status == "needs_review"


# ---------------------------------------------------------------------------
# Sentence back validation tests (unit-level, no DB needed)
# ---------------------------------------------------------------------------

def _base_card(card_type: str, back: str, front: str = "Front") -> dict:
    """Minimal valid card scaffold; override back to test sentence validation."""
    return {
        "card_type": card_type,
        "preposition": "an",
        "case": "Akkusativ",
        "sense_hint": "to get used to sth",
        "meaning_hint_ru": "привыкать к чему-либо",
        "object_reference_type": "abstract",
        "source_sentence_ru": "Я к этому привыкаю.",
        "target_sentence_de": back,
        "front": front,
        "back": back,
        "front_text": front,
        "back_text": back,
        "lemma": "sich gewöhnen",
    }


def test_wo_question_back_with_plus_separator_is_rejected() -> None:
    """LLM output like 'woran+gewöhne ich mich' must be rejected."""
    card = _base_card("verb_wo_question", "woran+gewöhne ich mich langsam?")
    errors = validate_card_output(card)
    assert any("+" in e for e in errors), f"Expected '+' error, got: {errors}"


def test_da_word_lowercase_back_is_rejected() -> None:
    card = _base_card("verb_da_word", "daran gewöhne ich mich langsam.")
    errors = validate_card_output(card)
    assert any("capital" in e.lower() or "uppercase" in e.lower() or "lowercase" in e.lower() for e in errors), (
        f"Expected capitalisation error, got: {errors}"
    )


def test_da_word_correct_back_passes() -> None:
    """'Daran gewöhne ich mich langsam.' is a valid back."""
    card = _base_card("verb_da_word", "Daran gewöhne ich mich langsam.")
    errors = validate_card_output(card)
    assert not errors, f"Expected no errors, got: {errors}"


def test_rektion_formula_plus_is_allowed() -> None:
    """'sich gewöhnen an + Akkusativ' must NOT be rejected by the '+' check."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "an",
        "case": "Akkusativ",
        "sense_hint": "to get used to sth",
        "meaning_hint_ru": "привыкать к чему-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich gewöhne mich langsam an das neue Leben.",
        "front": "sich gewöhnen ___ + welcher Kasus?",
        "back": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
        "front_text": "sich gewöhnen ___ + welcher Kasus?",
        "back_text": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
        "lemma": "sich gewöhnen",
    }
    errors = validate_card_output(card)
    assert not errors, f"Expected no errors for rektion formula, got: {errors}"


def test_production_back_plus_separator_is_rejected() -> None:
    """verb_production back must also not contain '+' word separator."""
    card = _base_card("verb_production", "ich+gewöhne mich an das neue Leben.")
    errors = validate_card_output(card)
    assert any("+" in e for e in errors), f"Expected '+' error, got: {errors}"


def test_wo_question_lowercase_back_is_rejected() -> None:
    """Back starting lowercase like 'woran gewöhne ich mich?' must be rejected."""
    card = _base_card("verb_wo_question", "woran gewöhne ich mich langsam?")
    errors = validate_card_output(card)
    assert any("capital" in e.lower() or "uppercase" in e.lower() or "lowercase" in e.lower() for e in errors), (
        f"Expected capitalisation error, got: {errors}"
    )


def test_wo_question_correct_back_passes() -> None:
    """'Woran gewöhne ich mich langsam?' is a valid back."""
    card = _base_card("verb_wo_question", "Woran gewöhne ich mich langsam?")
    errors = validate_card_output(card)
    assert not errors, f"Expected no errors, got: {errors}"


def test_da_word_back_with_plus_separator_is_rejected() -> None:
    """LLM output like 'daran+gewöhne mich langsam' must be rejected."""
    card = _base_card("verb_da_word", "daran+gewöhne mich langsam")
    errors = validate_card_output(card)
    assert any("+" in e for e in errors), f"Expected '+' error, got: {errors}"


# ---------------------------------------------------------------------------
# Simplified public API word_type tests (auto/verb/noun/adjective)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_api_accepts_simplified_word_type_verb(db_session) -> None:
    """word_type_override='verb' must produce verb cards (government auto-detected)."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    card_types = {c.card_type for c in cards}
    # Government auto-detected → rektion + production generated
    assert "verb_rektion" in card_types
    assert "verb_production" in card_types
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_api_accepts_simplified_word_type_noun(db_session) -> None:
    """word_type_override='noun' must produce noun cards."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="Antrag",
        word_type_override="noun",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert any(c.card_type == "noun_article_plural" for c in cards)
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_api_accepts_simplified_word_type_adjective(db_session) -> None:
    """word_type_override='adjective' must produce adjective cards (government auto-detected)."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="abhängig",
        word_type_override="adjective",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert any(c.card_type == "adj_rektion" for c in cards)
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_api_accepts_simplified_word_type_auto(db_session) -> None:
    """word_type_override='auto' must produce cards (LLM fully auto-detects type and government)."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="auto",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) >= 1
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_sich_gewoehnen_auto_detects_as_verb_with_government(db_session) -> None:
    """'sich gewöhnen' with word_type='verb' must be internally detected as verb_with_government
    and generate rektion + production cards (not just production)."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="sich gewöhnen",
        word_type_override="verb",
        context="Ich gewöhne mich langsam an das neue Leben.",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    card_types = {c.card_type for c in cards}
    assert "verb_rektion" in card_types, f"Expected verb_rektion for verb_with_government, got {card_types}"
    assert "verb_production" in card_types
    assert job.status in ("completed", "completed_with_errors")


@pytest.mark.asyncio
async def test_gehen_verb_without_government_no_rection_card(db_session) -> None:
    """A normal verb without government must produce verb_production but NOT verb_rektion.
    The generation must not crash when no government is found."""
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word="gehen",
        word_type_override="verb",
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    job = await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))
    ).scalars().all()
    card_types = {c.card_type for c in cards}
    # verb_without_government → only production cards, no rektion
    assert "verb_rektion" not in card_types, f"verb_rektion must not be generated for verb without government; got {card_types}"
    assert "verb_production" in card_types, f"verb_production must be generated; got {card_types}"
    assert job.status in ("completed", "completed_with_errors")


# ---------------------------------------------------------------------------
# Public WordType enum contract tests
# ---------------------------------------------------------------------------

def test_word_type_enum_contains_exactly_simplified_values() -> None:
    """Public WordType enum must expose only auto/verb/noun/adjective."""
    from backend.domain.statuses import WordType
    values = {wt.value for wt in WordType}
    assert values == {"auto", "verb", "noun", "adjective"}, (
        f"Unexpected WordType values: {values}. "
        "Remove 'with_government'/'without_government' from public enum."
    )


def test_word_type_enum_has_no_government_variants() -> None:
    """Public WordType must NOT contain 'with_government' or 'without_government' values."""
    from backend.domain.statuses import WordType
    for wt in WordType:
        assert "government" not in wt.value, (
            f"WordType.{wt.name} = {wt.value!r} exposes internal government distinction. "
            "This must not appear in the public API."
        )


def test_internal_word_type_enum_has_government_variants() -> None:
    """InternalWordType must retain government distinction for card generation logic."""
    from backend.domain.statuses import InternalWordType
    values = {wt.value for wt in InternalWordType}
    assert "verb_with_government" in values
    assert "verb_without_government" in values
    assert "adjective_with_government" in values
    assert "adjective_without_government" in values


# ---------------------------------------------------------------------------
# Separable verb validation tests
# ---------------------------------------------------------------------------

def test_teilnehmen_rektion_card_passes_validation() -> None:
    """teilnehmen is a separable verb: conjugated form 'nehme … teil' must pass
    verb_rektion example validation even though 'teilnehmen' is not a substring."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "an",
        "case": "Dativ",
        "sense_hint": "to participate in sth",
        "meaning_hint_ru": "участвовать в чём-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich nehme an der Besprechung teil.",
        "front": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back": "teilnehmen an + Dativ\nIch nehme an der Besprechung teil.",
        "front_text": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back_text": "teilnehmen an + Dativ\nIch nehme an der Besprechung teil.",
        "lemma": "teilnehmen",
    }
    errors = validate_card_output(card)
    assert not errors, f"teilnehmen rektion should pass, got: {errors}"


def test_aufhoeren_rektion_card_passes_validation() -> None:
    """aufhören is separable: 'hört auf' must pass verb_rektion validation."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "mit",
        "case": "Dativ",
        "sense_hint": "to stop doing sth",
        "meaning_hint_ru": "прекращать что-либо делать",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Er hört mit dem Rauchen auf.",
        "front": "aufhören (прекращать что-либо делать) ___ + welcher Kasus?",
        "back": "aufhören mit + Dativ\nEr hört mit dem Rauchen auf.",
        "front_text": "aufhören (прекращать что-либо делать) ___ + welcher Kasus?",
        "back_text": "aufhören mit + Dativ\nEr hört mit dem Rauchen auf.",
        "lemma": "aufhören",
    }
    errors = validate_card_output(card)
    assert not errors, f"aufhören rektion should pass, got: {errors}"


def test_mitteilen_prefix_preposition_is_rejected() -> None:
    """mitteilen: 'mit' is the separable prefix, not a governed preposition.
    verb_rektion with preposition='mit' must be rejected."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "mit",
        "case": "Dativ",
        "sense_hint": "to inform",
        "meaning_hint_ru": "сообщать",
        "object_reference_type": "person",
        "source_sentence_ru": None,
        "target_sentence_de": "Er teilt ihr die Neuigkeit mit.",
        "front": "mitteilen (сообщать) ___ + welcher Kasus?",
        "back": "mitteilen mit + Dativ\nEr teilt ihr die Neuigkeit mit.",
        "front_text": "mitteilen (сообщать) ___ + welcher Kasus?",
        "back_text": "mitteilen mit + Dativ\nEr teilt ihr die Neuigkeit mit.",
        "lemma": "mitteilen",
    }
    errors = validate_card_output(card)
    assert errors, "mitteilen mit + Dativ should be rejected (prefix-only, not real governance)"
    assert any("separable prefix" in e for e in errors), f"Expected prefix error, got: {errors}"


def test_unrelated_example_is_still_rejected() -> None:
    """A verb_rektion example that contains a completely unrelated verb must still be rejected."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "an",
        "case": "Dativ",
        "sense_hint": "to participate in sth",
        "meaning_hint_ru": "участвовать в чём-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich esse einen Apfel.",
        "front": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back": "teilnehmen an + Dativ\nIch esse einen Apfel.",
        "front_text": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back_text": "teilnehmen an + Dativ\nIch esse einen Apfel.",
        "lemma": "teilnehmen",
    }
    errors = validate_card_output(card)
    assert errors, "Example with unrelated verb should be rejected"


# ---------------------------------------------------------------------------
# Sense-hint validation tests (Rule 7 enforcement)
# ---------------------------------------------------------------------------

def test_verb_rektion_missing_sense_hint_is_rejected() -> None:
    """verb_rektion cards must carry sense_hint and meaning_hint_ru (Rule 7)."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "auf",
        "case": "Akkusativ",
        # No sense_hint or meaning_hint_ru
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich warte auf den Bus.",
        "front": "warten ___ + welcher Kasus?",
        "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
        "front_text": "warten ___ + welcher Kasus?",
        "back_text": "warten auf + Akkusativ\nIch warte auf den Bus.",
        "lemma": "warten",
    }
    errors = validate_card_output(card)
    assert any("sense_hint" in e for e in errors), f"Expected sense_hint error, got: {errors}"
    assert any("meaning_hint_ru" in e for e in errors), f"Expected meaning_hint_ru error, got: {errors}"


def test_verb_production_missing_sense_hint_is_rejected() -> None:
    """Governed verb_production cards (with preposition) must carry sense_hint and meaning_hint_ru."""
    card = {
        "card_type": "verb_production",
        "preposition": "auf",
        "case": "Akkusativ",
        # No sense_hint or meaning_hint_ru
        "object_reference_type": "thing",
        "source_sentence_ru": "Я жду автобус.",
        "target_sentence_de": "Ich warte auf den Bus.",
        "front": "Translate:\nЯ жду автобус.",
        "back": "Ich warte auf den Bus.",
        "front_text": "Translate:\nЯ жду автобус.",
        "back_text": "Ich warte auf den Bus.",
        "lemma": "warten",
    }
    errors = validate_card_output(card)
    assert any("sense_hint" in e for e in errors), f"Expected sense_hint error, got: {errors}"
    assert any("meaning_hint_ru" in e for e in errors), f"Expected meaning_hint_ru error, got: {errors}"


def test_verb_production_without_preposition_does_not_require_sense_hint() -> None:
    """verb_production cards without preposition (ungoverned verbs) do not require sense_hint."""
    card = {
        "card_type": "verb_production",
        "preposition": None,
        "case": None,
        "object_reference_type": "thing",
        "source_sentence_ru": "Я иду домой.",
        "target_sentence_de": "Ich gehe nach Hause.",
        "front": "Translate:\nЯ иду домой.",
        "back": "Ich gehe nach Hause.",
        "front_text": "Translate:\nЯ иду домой.",
        "back_text": "Ich gehe nach Hause.",
        "lemma": "gehen",
    }
    errors = validate_card_output(card)
    assert not errors, f"Ungoverned verb_production should pass without sense_hint, got: {errors}"


def test_verb_production_preposition_without_case_is_rejected() -> None:
    """verb_production must have both preposition+case or neither."""
    card = {
        "card_type": "verb_production",
        "preposition": "auf",
        "case": None,  # case missing while preposition is set
        "sense_hint": "to wait for",
        "meaning_hint_ru": "ждать чего-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": "Я жду автобус.",
        "target_sentence_de": "Ich warte auf den Bus.",
        "front": "Translate:\nЯ жду автобус.",
        "back": "Ich warte auf den Bus.",
        "front_text": "Translate:\nЯ жду автобус.",
        "back_text": "Ich warte auf den Bus.",
        "lemma": "warten",
    }
    errors = validate_card_output(card)
    assert any("both be present or both absent" in e for e in errors), (
        f"Expected preposition/case mismatch error, got: {errors}"
    )


def test_adj_rektion_missing_sense_hint_is_rejected() -> None:
    """adj_rektion cards must carry sense_hint and meaning_hint_ru."""
    card = {
        "card_type": "adj_rektion",
        "preposition": "von",
        "case": "Dativ",
        # No sense_hint or meaning_hint_ru
        "object_reference_type": "abstract",
        "source_sentence_ru": None,
        "target_sentence_de": "Er ist von seinen Eltern abhängig.",
        "front": "abhängig ___ + welcher Kasus?",
        "back": "abhängig von + Dativ",
        "front_text": "abhängig ___ + welcher Kasus?",
        "back_text": "abhängig von + Dativ",
        "lemma": "abhängig",
    }
    errors = validate_card_output(card)
    assert any("sense_hint" in e for e in errors), f"Expected sense_hint error, got: {errors}"
    assert any("meaning_hint_ru" in e for e in errors), f"Expected meaning_hint_ru error, got: {errors}"
# ---------------------------------------------------------------------------

def _make_session_and_item(db_session, word: str, word_type: str | None = None):
    """Helper: create and flush a Session + InputItem, return (session, item)."""
    import uuid as _uuid
    session = SessionModel(id=str(_uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    item = InputItem(
        id=str(_uuid.uuid4()),
        session_id=session.id,
        word=word,
        word_type_override=word_type,
    )
    db_session.add(item)
    return session, item


@pytest.mark.asyncio
async def test_antrag_generates_max_2_cards(db_session) -> None:
    """Antrag (noun) must produce at most 2 cards: noun_article_plural + one noun_collocation."""
    session, item = _make_session_and_item(db_session, "Antrag", "noun")
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) <= 2, f"Antrag should produce at most 2 cards, got {len(cards)}: {[c.card_type for c in cards]}"
    card_types = {c.card_type for c in cards}
    assert "noun_article_plural" in card_types
    collocation_cards = [c for c in cards if c.card_type == "noun_collocation"]
    assert len(collocation_cards) <= 1, "At most one noun_collocation card allowed"


@pytest.mark.asyncio
async def test_warten_generates_max_2_cards(db_session) -> None:
    """warten (verb_with_government) must produce at most 2 cards: verb_rektion + verb_production."""
    session, item = _make_session_and_item(db_session, "warten", "verb_with_government")
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) <= 2, f"warten should produce at most 2 cards, got {len(cards)}: {[c.card_type for c in cards]}"
    card_types = {c.card_type for c in cards}
    assert "verb_rektion" in card_types
    assert "verb_production" in card_types
    assert "verb_wo_question" not in card_types
    assert "verb_da_word" not in card_types


@pytest.mark.asyncio
async def test_abhaengig_generates_max_2_cards(db_session) -> None:
    """abhängig (adjective_with_government) must produce at most 2 cards: adj_rektion + adj_production."""
    session, item = _make_session_and_item(db_session, "abhängig", "adjective_with_government")
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) <= 2, f"abhängig should produce at most 2 cards, got {len(cards)}: {[c.card_type for c in cards]}"
    card_types = {c.card_type for c in cards}
    assert "adj_rektion" in card_types
    assert "adj_production" in card_types


class TwoPatternGovernanceProvider:
    async def generate(self, word, word_type, context=None):
        del word_type, context
        return {
            "input_word": word,
            "detected_word_type": "verb_with_government",
            "lemma": "bestehen",
            "cards": [
                {
                    "card_type": "verb_rektion",
                    "preposition": "aus",
                    "case": "Dativ",
                    "sense_hint": "to consist of",
                    "meaning_hint_ru": "состоять из",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": None,
                    "target_sentence_de": "Das Team besteht aus drei Personen.",
                    "front": "bestehen ___ + welcher Kasus? (состоять из; to consist of)",
                    "back": "bestehen aus + Dativ\nDas Team besteht aus drei Personen.",
                    "front_text": "bestehen ___ + welcher Kasus? (состоять из; to consist of)",
                    "back_text": "bestehen aus + Dativ\nDas Team besteht aus drei Personen.",
                },
                {
                    "card_type": "verb_production",
                    "preposition": "aus",
                    "case": "Dativ",
                    "sense_hint": "to consist of",
                    "meaning_hint_ru": "состоять из",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": "Команда состоит из трёх человек.",
                    "target_sentence_de": "Das Team besteht aus drei Personen.",
                    "front": "Translate:\nКоманда состоит из трёх человек.",
                    "back": "Das Team besteht aus drei Personen.",
                    "front_text": "Translate:\nКоманда состоит из трёх человек.",
                    "back_text": "Das Team besteht aus drei Personen.",
                },
                {
                    "card_type": "verb_rektion",
                    "preposition": "auf",
                    "case": "Dativ",
                    "sense_hint": "to insist on",
                    "meaning_hint_ru": "настаивать на",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": None,
                    "target_sentence_de": "Er besteht auf einer Antwort.",
                    "front": "bestehen ___ + welcher Kasus? (настаивать на; to insist on)",
                    "back": "bestehen auf + Dativ\nEr besteht auf einer Antwort.",
                    "front_text": "bestehen ___ + welcher Kasus? (настаивать на; to insist on)",
                    "back_text": "bestehen auf + Dativ\nEr besteht auf einer Antwort.",
                },
                {
                    "card_type": "verb_production",
                    "preposition": "auf",
                    "case": "Dativ",
                    "sense_hint": "to insist on",
                    "meaning_hint_ru": "настаивать на",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": "Он настаивает на ответе.",
                    "target_sentence_de": "Er besteht auf einer Antwort.",
                    "front": "Translate:\nОн настаивает на ответе.",
                    "back": "Er besteht auf einer Antwort.",
                    "front_text": "Translate:\nОн настаивает на ответе.",
                    "back_text": "Er besteht auf einer Antwort.",
                },
                {
                    "card_type": "verb_rektion",
                    "preposition": "aus",
                    "case": "Dativ",
                    "sense_hint": "duplicate",
                    "meaning_hint_ru": "дубликат",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": None,
                    "target_sentence_de": "Der Ring besteht aus Gold.",
                    "front": "bestehen ___ + welcher Kasus? (duplicate)",
                    "back": "bestehen aus + Dativ\nDer Ring besteht aus Gold.",
                    "front_text": "bestehen ___ + welcher Kasus? (duplicate)",
                    "back_text": "bestehen aus + Dativ\nDer Ring besteht aus Gold.",
                },
            ],
        }


@pytest.mark.asyncio
async def test_two_pattern_governed_verb_defaults_to_four_cards(db_session) -> None:
    session, item = _make_session_and_item(db_session, "bestehen", "verb_with_government")
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=TwoPatternGovernanceProvider())
    await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) == 4
    assert [c.card_type for c in cards].count("verb_rektion") == 2
    assert [c.card_type for c in cards].count("verb_production") == 2
    assert {(c.preposition, c.case) for c in cards} == {("aus", "Dativ"), ("auf", "Dativ")}
    assert all(c.sense_hint and c.meaning_hint_ru for c in cards)


@pytest.mark.asyncio
async def test_context_selects_matching_governance_pattern(db_session) -> None:
    session, item = _make_session_and_item(db_session, "bestehen", "verb_with_government")
    item.context = "Das Haus besteht aus Holz."
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=TwoPatternGovernanceProvider())
    await service.generate_for_session(session.id, [item])

    cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()
    assert len(cards) == 2
    assert {c.card_type for c in cards} == {"verb_rektion", "verb_production"}
    assert {(c.preposition, c.case) for c in cards} == {("aus", "Dativ")}
    assert all(c.sense_hint and c.meaning_hint_ru for c in cards)


@pytest.mark.asyncio
async def test_batch_no_item_exceeds_2_needs_review_cards(db_session) -> None:
    """No input item in a default-mode batch may produce more than 2 needs_review cards."""
    import uuid as _uuid

    session = SessionModel(id=str(_uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)

    words = [
        ("Antrag", "noun"),
        ("warten", "verb_with_government"),
        ("abhängig", "adjective_with_government"),
        ("sich gewöhnen", "verb_with_government"),
    ]
    items = []
    for word, wt in words:
        item = InputItem(
            id=str(_uuid.uuid4()),
            session_id=session.id,
            word=word,
            word_type_override=wt,
        )
        db_session.add(item)
        items.append(item)
    await db_session.flush()

    service = CardGenerationService(db=db_session, llm_provider=MockLLMProvider())
    await service.generate_for_session(session.id, items)

    all_cards = (await db_session.execute(select(GeneratedCard).where(GeneratedCard.session_id == session.id))).scalars().all()

    for item in items:
        item_cards = [c for c in all_cards if c.input_item_id == item.id and c.review_status == "needs_review"]
        assert len(item_cards) <= 2, (
            f"Item '{item.word}' produced {len(item_cards)} needs_review cards "
            f"(max 2 allowed): {[c.card_type for c in item_cards]}"
        )
