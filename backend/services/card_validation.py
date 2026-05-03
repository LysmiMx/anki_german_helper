from typing import Any

from backend.domain.card_types import validate_card_output


REQUIRED_TOP_LEVEL_FIELDS = ("input_word", "detected_word_type", "lemma", "cards")


def validate_llm_response(response: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate top-level LLM response and per-card payloads."""
    errors: list[str] = []
    valid_cards: list[dict[str, Any]] = []

    for field in REQUIRED_TOP_LEVEL_FIELDS:
        if field not in response:
            errors.append(f"{field} is required")

    cards = response.get("cards")
    if not isinstance(cards, list):
        errors.append("cards must be a list")
        return valid_cards, errors

    lemma = response.get("lemma")
    for index, card in enumerate(cards):
        if not isinstance(card, dict):
            errors.append(f"cards[{index}] must be an object")
            continue
        card_with_context = {"lemma": lemma, **card}
        card_errors = validate_card_output(card_with_context)
        if card_errors:
            errors.extend(f"cards[{index}]: {error}" for error in card_errors)
            continue
        valid_cards.append(card_with_context)

    return valid_cards, errors
