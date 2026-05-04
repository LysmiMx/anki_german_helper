"""Regression tests for QA-report blockers.

Covers:
  - Unicode / encoding: Cyrillic and umlauts survive validation, storage, and serialisation.
  - Fake verb government: mitteilen must not produce a verb_rektion card with a hallucinated preposition.
  - verb_rektion validator: conjugated / reflexive / separable examples must pass.
  - Bridge poll-loop exception logging (BUG-007 fix).
  - Temperature parameter guard for o-series models (BUG-009 fix).
  - Source metadata: cards carry real provider label, not 'mock:<word>' (BUG-004 fix).
  - Manual retry delivery regression (TC-014 variant).
"""
from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.card_types import VALID_GERMAN_PREPOSITIONS, validate_card_output
from backend.domain.models import (
    Base,
    DeliveryRecord,
    GeneratedCard,
    InputItem,
    User,
)
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus, DeliveryStatus
from backend.services.card_generation import CardGenerationService, _provider_source_label
from backend.services.llm_mock_provider import MockLLMProvider
from backend.services.send_service import SendService


# ---------------------------------------------------------------------------
# Shared DB fixtures
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

async def _generate_word(
    db_session,
    word: str,
    word_type: str = "verb_with_government",
    context: str | None = None,
    provider=None,
) -> list[GeneratedCard]:
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    item = InputItem(
        id=str(uuid.uuid4()),
        session_id=session.id,
        word=word,
        word_type_override=word_type,
        context=context,
    )
    db_session.add(item)
    await db_session.flush()

    service = CardGenerationService(
        db=db_session,
        llm_provider=provider or MockLLMProvider(),
    )
    await service.generate_for_session(session.id, [item])

    cards = (
        await db_session.execute(
            select(GeneratedCard).where(GeneratedCard.session_id == session.id)
        )
    ).scalars().all()
    return list(cards)


# ===========================================================================
# BUG-001 — Unicode / encoding
# ===========================================================================

class UnicodeTestProvider:
    """Provider that returns cards with Russian Cyrillic and German umlauts."""

    async def generate(self, word, word_type, context=None):
        return {
            "input_word": word,
            "detected_word_type": "verb_with_government",
            "lemma": word,
            "cards": [
                {
                    "card_type": "verb_rektion",
                    "preposition": "über",
                    "case": "Akkusativ",
                    "sense_hint": "über etwas nachdenken",
                    "meaning_hint_ru": "Я жду автобус",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": None,
                    "target_sentence_de": f"Ich denke über {word} nach.",
                    "front_text": f"{word} (Я жду автобус) ___ + welcher Kasus?",
                    "back_text": f"{word} über + Akkusativ\nIch denke über {word} nach.",
                    "front": f"{word} (Я жду автобус) ___ + welcher Kasus?",
                    "back": f"{word} über + Akkusativ\nIch denke über {word} nach.",
                    "warnings": [],
                    "confidence": 0.9,
                },
                {
                    "card_type": "verb_production",
                    "preposition": "über",
                    "case": "Akkusativ",
                    "sense_hint": "über etwas nachdenken",
                    "meaning_hint_ru": "подать заявление",
                    "object_reference_type": "abstract",
                    "source_sentence_ru": "Я жду автобус.",
                    "target_sentence_de": f"Ich denke über {word} nach.",
                    "front_text": "Translate:\nЯ жду автобус.",
                    "back_text": f"Ich denke über {word} nach.",
                    "front": "Translate:\nЯ жду автобус.",
                    "back": f"Ich denke über {word} nach.",
                    "warnings": [],
                    "confidence": 0.9,
                },
            ],
        }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "word, cyrillic_field, umlaut_check",
    [
        ("über", "Я жду автобус", "über"),
        ("abhängig", "подать заявление", "abhängig"),
        ("Anträge", "Я жду автобус", "Anträge"),
        ("für", "подать заявление", "für"),
    ],
    ids=["ueber", "abhaengig", "antraege", "fuer"],
)
async def test_unicode_survives_storage_and_serialisation(
    db_session, word, cyrillic_field, umlaut_check
) -> None:
    """Cyrillic and German umlauts must survive DB storage intact."""
    cards = await _generate_word(
        db_session, word, provider=UnicodeTestProvider()
    )
    assert cards, f"No cards generated for {word!r}"

    # Check DB storage: read directly from the ORM objects
    for card in cards:
        if card.meaning_hint_ru:
            # Must not contain replacement characters or question marks
            assert "?" not in card.meaning_hint_ru or cyrillic_field in card.meaning_hint_ru, (
                f"meaning_hint_ru corrupted: {card.meaning_hint_ru!r}"
            )
            assert "\ufffd" not in card.meaning_hint_ru, (
                f"meaning_hint_ru contains replacement char: {card.meaning_hint_ru!r}"
            )
        if card.front:
            assert "\ufffd" not in card.front, f"front corrupted: {card.front!r}"
        if card.back:
            assert umlaut_check.lower() in card.back.lower() or umlaut_check in card.front, (
                f"umlaut lost in card back: {card.back!r}"
            )

    # Check that JSON round-trip via ensure_ascii=False preserves content
    rektion = next((c for c in cards if c.card_type == "verb_rektion"), None)
    assert rektion is not None
    payload = {
        "meaning_hint_ru": rektion.meaning_hint_ru,
        "front": rektion.front,
        "back": rektion.back,
    }
    serialised = json.dumps(payload, ensure_ascii=False)
    roundtripped = json.loads(serialised)
    assert roundtripped["meaning_hint_ru"] == rektion.meaning_hint_ru
    assert roundtripped["front"] == rektion.front


@pytest.mark.asyncio
async def test_sich_erinnern_russian_hint_preserved(db_session) -> None:
    """sich erinnern production card must preserve Cyrillic meaning_hint_ru in DB."""

    class SichErinnerProvider:
        async def generate(self, word, word_type, context=None):
            return {
                "input_word": word,
                "detected_word_type": "verb_with_government",
                "lemma": "sich erinnern",
                "cards": [
                    {
                        "card_type": "verb_rektion",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "sense_hint": "to remember sth",
                        "meaning_hint_ru": "помнить о чём-либо",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": None,
                        "target_sentence_de": "Ich erinnere mich an den Termin.",
                        "front_text": "sich erinnern (помнить о чём-либо) ___ + welcher Kasus?",
                        "back_text": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
                        "front": "sich erinnern (помнить о чём-либо) ___ + welcher Kasus?",
                        "back": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                ],
            }

    cards = await _generate_word(
        db_session,
        "sich erinnern",
        context="Ich erinnere mich an den Termin.",
        provider=SichErinnerProvider(),
    )
    rektion = next((c for c in cards if c.card_type == "verb_rektion"), None)
    assert rektion is not None, "verb_rektion card for sich erinnern not generated"
    assert rektion.meaning_hint_ru == "помнить о чём-либо", (
        f"Cyrillic meaning_hint_ru corrupted: {rektion.meaning_hint_ru!r}"
    )
    assert "\ufffd" not in (rektion.meaning_hint_ru or "")
    assert "\ufffd" not in (rektion.front or "")


# ===========================================================================
# BUG-002 — Fake verb government (hallucinated prepositions)
# ===========================================================================

def _make_rektion_card(lemma: str, preposition: str, example: str) -> dict:
    return {
        "card_type": "verb_rektion",
        "preposition": preposition,
        "case": "Akkusativ",
        "sense_hint": "test",
        "meaning_hint_ru": "тест",
        "object_reference_type": "abstract",
        "source_sentence_ru": None,
        "target_sentence_de": example,
        "front": f"{lemma} (тест) ___ + welcher Kasus?",
        "back": f"{lemma} {preposition} + Akkusativ\n{example}",
        "front_text": f"{lemma} (тест) ___ + welcher Kasus?",
        "back_text": f"{lemma} {preposition} + Akkusativ\n{example}",
        "lemma": lemma,
    }


@pytest.mark.parametrize(
    "fake_prep",
    ["keine", "nicht", "kein", "jemanden", "etwas", "niemanden", "bitte"],
    ids=["keine", "nicht", "kein", "jemanden", "etwas", "niemanden", "bitte"],
)
def test_fake_preposition_is_rejected(fake_prep: str) -> None:
    """Non-preposition values must be rejected as hallucinated government."""
    card = _make_rektion_card("mitteilen", fake_prep, f"Ich teile dir die Nachricht {fake_prep} mit.")
    errors = validate_card_output(card)
    assert errors, f"Expected validation error for fake preposition {fake_prep!r}, got none"
    assert any("not a valid German preposition" in e or "hallucinated" in e for e in errors), (
        f"Expected 'not a valid German preposition' error, got: {errors}"
    )


def test_keine_akkusativ_rejected_for_mitteilen() -> None:
    """Exact reproduction of the QA bug: mitteilen keine + Akkusativ must be rejected."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "keine",
        "case": "Akkusativ",
        "sense_hint": "to inform",
        "meaning_hint_ru": "сообщать",
        "object_reference_type": "abstract",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich teile dir die Information keine mit.",
        "front": "mitteilen (сообщать) ___ + welcher Kasus?",
        "back": "mitteilen keine + Akkusativ\nIch teile dir die Information keine mit.",
        "front_text": "mitteilen (сообщать) ___ + welcher Kasus?",
        "back_text": "mitteilen keine + Akkusativ\nIch teile dir die Information keine mit.",
        "lemma": "mitteilen",
    }
    errors = validate_card_output(card)
    assert errors, "mitteilen keine + Akkusativ must be rejected"


@pytest.mark.asyncio
async def test_mitteilen_with_context_produces_no_rektion_card(db_session) -> None:
    """Mock provider correctly returns mitteilen as verb_without_government.
    If a real LLM were to hallucinate a rektion card, the validator would block it.
    """
    cards = await _generate_word(
        db_session,
        "mitteilen",
        word_type="verb",
        context="Ich teile dir die Information mit.",
    )
    rektion_cards = [c for c in cards if c.card_type == "verb_rektion"]
    assert not rektion_cards, (
        f"mitteilen must not produce any verb_rektion card; got: "
        f"{[(c.preposition, c.back) for c in rektion_cards]}"
    )


def test_valid_prepositions_pass_validation() -> None:
    """Real German prepositions must not be blocked by the whitelist check."""
    for prep in ["auf", "an", "über", "von", "mit", "für", "in", "aus"]:
        # Use "warten" which contains "wart" — a stem that matches "Ich warte auf..."
        example = f"Ich warte {prep} den Bus."
        card = _make_rektion_card("warten", prep, example)
        # Remove lemma check interference: use a generic example that contains the stem
        card["target_sentence_de"] = f"Ich warte {prep} den Bus."
        errors = [e for e in validate_card_output(card) if "not a valid German preposition" in e]
        assert not errors, f"Preposition {prep!r} should not be blocked by whitelist check, got: {errors}"


# ===========================================================================
# BUG-003 — verb_rektion validator accepts conjugated/reflexive/separable forms
# ===========================================================================

def test_warten_conjugated_warte_passes_validation() -> None:
    """warten + 'Ich warte auf den Bus.' must pass verb_rektion validation."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "auf",
        "case": "Akkusativ",
        "sense_hint": "to wait for",
        "meaning_hint_ru": "ждать чего-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich warte auf den Bus.",
        "front": "warten (ждать чего-либо) ___ + welcher Kasus?",
        "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
        "front_text": "warten (ждать чего-либо) ___ + welcher Kasus?",
        "back_text": "warten auf + Akkusativ\nIch warte auf den Bus.",
        "lemma": "warten",
    }
    errors = validate_card_output(card)
    assert not errors, f"warten + 'Ich warte auf den Bus.' should pass, got: {errors}"


def test_sich_erinnern_conjugated_erinnere_passes_validation() -> None:
    """sich erinnern + 'Ich erinnere mich an den Termin.' must pass verb_rektion validation."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "an",
        "case": "Akkusativ",
        "sense_hint": "to remember sth",
        "meaning_hint_ru": "помнить о чём-либо",
        "object_reference_type": "abstract",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich erinnere mich an den Termin.",
        "front": "sich erinnern (помнить о чём-либо) ___ + welcher Kasus?",
        "back": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
        "front_text": "sich erinnern (помнить о чём-либо) ___ + welcher Kasus?",
        "back_text": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
        "lemma": "sich erinnern",
    }
    errors = validate_card_output(card)
    assert not errors, f"sich erinnern conjugated form should pass validation, got: {errors}"


def test_teilnehmen_separable_nehme_teil_passes_validation() -> None:
    """teilnehmen separable: 'Ich nehme an dem Kurs teil.' must pass."""
    card = {
        "card_type": "verb_rektion",
        "preposition": "an",
        "case": "Dativ",
        "sense_hint": "to participate in sth",
        "meaning_hint_ru": "участвовать в чём-либо",
        "object_reference_type": "thing",
        "source_sentence_ru": None,
        "target_sentence_de": "Ich nehme an dem Kurs teil.",
        "front": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back": "teilnehmen an + Dativ\nIch nehme an dem Kurs teil.",
        "front_text": "teilnehmen (участвовать в чём-либо) ___ + welcher Kasus?",
        "back_text": "teilnehmen an + Dativ\nIch nehme an dem Kurs teil.",
        "lemma": "teilnehmen",
    }
    errors = validate_card_output(card)
    assert not errors, f"teilnehmen 'nehme...teil' should pass, got: {errors}"


@pytest.mark.asyncio
async def test_warten_auf_generates_rektion_card_via_mock(db_session) -> None:
    """TC-003 regression: warten + context 'Ich warte auf den Bus.' must produce verb_rektion."""
    cards = await _generate_word(
        db_session,
        "warten",
        context="Ich warte auf den Bus.",
    )
    rektion = next((c for c in cards if c.card_type == "verb_rektion"), None)
    assert rektion is not None, "verb_rektion card for warten must be generated"
    assert rektion.preposition == "auf"
    assert rektion.stable_id == "de_verb_rektion_warten_auf_akk"


@pytest.mark.asyncio
async def test_sich_erinnern_generates_rektion_card_via_custom_provider(db_session) -> None:
    """TC-005 regression: sich erinnern + conjugated context must produce verb_rektion."""

    class SichErinnerProvider:
        async def generate(self, word, word_type, context=None):
            return {
                "input_word": word,
                "detected_word_type": "verb_with_government",
                "lemma": "sich erinnern",
                "cards": [
                    {
                        "card_type": "verb_rektion",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "sense_hint": "to remember sth",
                        "meaning_hint_ru": "вспоминать о чём-либо",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": None,
                        "target_sentence_de": "Ich erinnere mich an den Termin.",
                        "front": "sich erinnern (вспоминать о чём-либо) ___ + welcher Kasus?",
                        "back": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
                        "front_text": "sich erinnern (вспоминать о чём-либо) ___ + welcher Kasus?",
                        "back_text": "sich erinnern an + Akkusativ\nIch erinnere mich an den Termin.",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                    {
                        "card_type": "verb_production",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "sense_hint": "to remember sth",
                        "meaning_hint_ru": "вспоминать о чём-либо",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": "Я вспоминаю о встрече.",
                        "target_sentence_de": "Ich erinnere mich an das Treffen.",
                        "front": "Translate:\nЯ вспоминаю о встрече.",
                        "back": "Ich erinnere mich an das Treffen.",
                        "front_text": "Translate:\nЯ вспоминаю о встрече.",
                        "back_text": "Ich erinnere mich an das Treffen.",
                        "warnings": [],
                        "confidence": 0.92,
                    },
                ],
            }

    cards = await _generate_word(
        db_session,
        "sich erinnern",
        context="Ich erinnere mich an den Termin.",
        provider=SichErinnerProvider(),
    )
    rektion = next((c for c in cards if c.card_type == "verb_rektion"), None)
    assert rektion is not None, (
        f"verb_rektion card for sich erinnern must not be dropped; got cards: "
        f"{[(c.card_type, c.preposition) for c in cards]}"
    )
    assert rektion.preposition == "an"


# ===========================================================================
# BUG-004 — Source metadata
# ===========================================================================

def test_source_label_mock_provider() -> None:
    """MockLLMProvider must produce source label 'mock'."""
    provider = MockLLMProvider()
    assert _provider_source_label(provider) == "mock"


def test_source_label_openai_provider() -> None:
    """OpenAILLMProvider must produce source label 'openai:<model>'."""
    from unittest.mock import patch

    with patch("backend.config.settings") as mock_settings:
        mock_settings.llm_api_key = "sk-test"
        mock_settings.llm_model = "gpt-4o"
        mock_settings.llm_temperature = 0.2

        from backend.services.llm_openai_provider import OpenAILLMProvider
        provider = OpenAILLMProvider()
        label = _provider_source_label(provider)

    assert label == "openai:gpt-4o", f"Unexpected source label: {label!r}"


@pytest.mark.asyncio
async def test_cards_store_mock_source_label(db_session) -> None:
    """Cards generated with MockLLMProvider must have source='mock', not 'mock:<word>'."""
    cards = await _generate_word(db_session, "warten")
    assert cards, "Expected at least one card"
    for card in cards:
        assert card.source == "mock", (
            f"Expected source='mock', got {card.source!r}"
        )


# ===========================================================================
# BUG-005/BUG-009 — Temperature parameter guard
# ===========================================================================

def test_o1_model_does_not_support_temperature() -> None:
    from backend.services.llm_openai_provider import _model_supports_temperature
    assert not _model_supports_temperature("o1")
    assert not _model_supports_temperature("o1-mini")
    assert not _model_supports_temperature("o1-2024-12-17")
    assert not _model_supports_temperature("o3-mini")
    assert not _model_supports_temperature("o4-mini")
    assert not _model_supports_temperature("gpt-5")
    assert not _model_supports_temperature("gpt-5-mini")


def test_standard_models_support_temperature() -> None:
    from backend.services.llm_openai_provider import _model_supports_temperature
    assert _model_supports_temperature("gpt-4o")
    assert _model_supports_temperature("gpt-4-turbo")
    assert _model_supports_temperature("gpt-3.5-turbo")
    assert _model_supports_temperature("gpt-4o-mini")


# ===========================================================================
# BUG-007 — Bridge poll loop logs exceptions
# ===========================================================================

def test_poll_loop_has_logger() -> None:
    """Verify the poll loop module has a logger and no bare except:pass block."""
    import inspect
    from bridge import poll_loop as pl_module

    source = inspect.getsource(pl_module)
    assert "logger" in source, "poll_loop must use a logger"
    assert "logger.error" in source, "poll_loop must log errors"
    # The bare 'except Exception: pass' pattern must not be present
    assert "except Exception:\n            pass" not in source
    assert "except Exception: pass" not in source


# ===========================================================================
# Retry delivery regression (TC-019 variant)
# ===========================================================================

@pytest.fixture
async def base_entities(db_session):
    recipient = User(id=str(uuid.uuid4()), display_name="Owner")
    db_session.add(recipient)

    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()

    item = InputItem(id=str(uuid.uuid4()), session_id=session.id, word="warten")
    db_session.add(item)
    await db_session.flush()

    card = GeneratedCard(
        id=str(uuid.uuid4()),
        session_id=session.id,
        input_item_id=item.id,
        stable_id=f"de_verb_rektion_warten_auf_akk_{uuid.uuid4()}",
        card_type="verb_rektion",
        front="warten (ждать чего-либо) ___ + welcher Kasus?",
        back="warten auf + Akkusativ\nIch warte auf den Bus.",
        review_status=CardReviewStatus.APPROVED.value,
        source="mock",
        tags=["german"],
    )
    db_session.add(card)
    await db_session.commit()
    return recipient, card


@pytest.mark.asyncio
async def test_retry_delivery_flow(db_session, base_entities) -> None:
    """Manual retry regression test.

    Simulate: AnkiConnect unavailable → delivery stays failed →
    manual retry → status becomes pending again → bridge re-claims.
    """
    from backend.routes.bridge_routes import ResultReport, report_result
    from backend.routes.retry import retry_delivery
    from backend.services.claim_lease import claim_pending_records

    recipient, card = base_entities

    # Step 1: Create delivery record (simulating explicit Send)
    result = await SendService(db_session).send_cards([card.id], [recipient.id])
    assert result["created_delivery_records"] == 1

    records = (
        await db_session.execute(
            select(DeliveryRecord).where(DeliveryRecord.card_id == card.id)
        )
    ).scalars().all()
    assert len(records) == 1
    record = records[0]
    assert record.delivery_status == DeliveryStatus.PENDING.value

    # Step 2: Simulate AnkiConnect being unavailable — bridge claims then reports failure
    claimed = await claim_pending_records(db_session, recipient.id, "bridge-test")
    assert len(claimed) == 1
    await db_session.refresh(record)
    assert record.delivery_status == DeliveryStatus.IMPORTING.value

    # Bridge reports failure (AnkiConnect unreachable)
    await report_result(
        ResultReport(
            delivery_id=record.id,
            outcome="failed",
            stable_id=card.stable_id,
            error="AnkiConnect unreachable",
        ),
        principal={"user_id": recipient.id},
        db=db_session,
    )
    await db_session.refresh(record)
    assert record.delivery_status == DeliveryStatus.FAILED.value, (
        f"Expected failed after AnkiConnect error, got {record.delivery_status}"
    )

    # Step 3: Manual retry via retry endpoint
    retry_result = await retry_delivery(card.id, db=db_session)
    assert retry_result["retried"] == 1
    await db_session.refresh(record)
    assert record.delivery_status == DeliveryStatus.PENDING.value, (
        "After retry, delivery record must be pending again"
    )

    # Step 4: AnkiConnect now available — bridge re-claims and imports successfully
    claimed2 = await claim_pending_records(db_session, recipient.id, "bridge-test")
    assert len(claimed2) == 1
    await report_result(
        ResultReport(
            delivery_id=record.id,
            outcome="imported",
            stable_id=card.stable_id,
        ),
        principal={"user_id": recipient.id},
        db=db_session,
    )
    await db_session.refresh(record)
    assert record.delivery_status == DeliveryStatus.IMPORTED.value, (
        "After successful retry import, status must be imported"
    )
