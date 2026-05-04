import re

from backend.domain.statuses import CardType, InternalWordType


SUPPORTED_CARD_TYPES: tuple[CardType, ...] = tuple(CardType)

# Card types generated in default mode (no extra user settings required).
# Keys are InternalWordType values as returned by the LLM's detected_word_type field.
DEFAULT_CARD_TYPES: dict[str, list[str]] = {
    InternalWordType.VERB_WITH_GOVERNMENT.value: [
        CardType.VERB_REKTION.value,
        CardType.VERB_PRODUCTION.value,
    ],
    InternalWordType.VERB_WITHOUT_GOVERNMENT.value: [
        CardType.VERB_PRODUCTION.value,
    ],
    InternalWordType.NOUN.value: [
        CardType.NOUN_ARTICLE_PLURAL.value,
        CardType.NOUN_COLLOCATION.value,
    ],
    InternalWordType.ADJECTIVE_WITH_GOVERNMENT.value: [
        CardType.ADJ_REKTION.value,
        CardType.ADJ_PRODUCTION.value,
    ],
    InternalWordType.ADJECTIVE_WITHOUT_GOVERNMENT.value: [
        CardType.ADJ_PRODUCTION.value,
    ],
}

# Card types that are opt-in: only generated when explicitly enabled via settings,
# extended/grammar-drill session mode, or per-word manual request.
OPTIONAL_CARD_TYPES: dict[str, list[str]] = {
    InternalWordType.VERB_WITH_GOVERNMENT.value: [
        CardType.VERB_WO_QUESTION.value,
        CardType.VERB_DA_WORD.value,
    ],
}

# Full set per word type (default + optional), kept for reference and LLM prompts.
WORD_TYPE_TO_CARD_TYPES: dict[str, list[str]] = {
    word_type: DEFAULT_CARD_TYPES.get(word_type, []) + OPTIONAL_CARD_TYPES.get(word_type, [])
    for word_type in {wt.value for wt in InternalWordType}
}

VALID_CASES = {"Nominativ", "Akkusativ", "Dativ", "Genitiv"}
VALID_ARTICLES = {"der", "die", "das"}
VALID_OBJECT_REFERENCE_TYPES = {"person", "thing", "abstract", "unknown"}
WO_DA_VALID_OBJECT_TYPES = {"thing", "abstract"}

_GOVERNMENT_CARD_TYPES = {
    CardType.VERB_REKTION.value,
    CardType.VERB_WO_QUESTION.value,
    CardType.VERB_DA_WORD.value,
    CardType.ADJ_REKTION.value,
    CardType.ADJ_PRODUCTION.value,
}

# Production card types that carry a governed preposition+case when generated
# for a verb/adjective with government.  sense_hint and meaning_hint_ru are
# required on these cards whenever preposition and case are both present.
_GOVERNED_PRODUCTION_TYPES = {
    CardType.VERB_PRODUCTION.value,
    CardType.ADJ_PRODUCTION.value,
}

# Sentence card types whose `back` must be a proper German sentence, not a formula
_SENTENCE_BACK_CARD_TYPES = {
    CardType.VERB_PRODUCTION.value,
    CardType.VERB_WO_QUESTION.value,
    CardType.VERB_DA_WORD.value,
    CardType.ADJ_PRODUCTION.value,
}

# Rektion formula pattern: "{verb/adj} {prep} + {Case}" — "+" is allowed only here
_REKTION_FORMULA_RE = re.compile(r"^\S.+\s\S+\s\+\s(Nominativ|Akkusativ|Dativ|Genitiv)", re.IGNORECASE)

# Whitelist of real German prepositions that can govern a case.
# This is used to reject hallucinated "governments" like "keine + Akkusativ".
# The list is intentionally broad — it includes all common prepositions plus
# contracted forms. Additions are welcome; removals require careful thought.
VALID_GERMAN_PREPOSITIONS: frozenset[str] = frozenset({
    # Two-way prepositions (Wechselpräpositionen)
    "an", "auf", "hinter", "in", "neben", "über", "unter", "vor", "zwischen",
    # Akkusativ only
    "bis", "durch", "entlang", "für", "gegen", "ohne", "um", "wider",
    # Dativ only
    "ab", "aus", "außer", "bei", "gegenüber", "mit", "nach", "seit",
    "von", "zu", "zufolge",
    # Genitiv
    "anstatt", "aufgrund", "außerhalb", "innerhalb", "statt", "trotz",
    "während", "wegen", "dank", "laut", "mithilfe", "anhand",
    # Common contracted forms sometimes emitted as prepositions
    "am", "ans", "aufs", "beim", "ins", "im", "vom", "zum", "zur",
    # Occasional LLM outputs for phrasal government
    "mit", "zu",
})


def _check_sentence_back(card_type: str, back: str) -> list[str]:
    """Validate that a sentence `back` field is a proper German sentence."""
    errors: list[str] = []
    if not back:
        return errors

    # Use only the first line (rektion cards have "formula\nexample" on separate lines)
    first_line = back.split("\n")[0].strip()

    # "+" is only allowed in rektion formula lines like "warten auf + Akkusativ"
    if "+" in first_line and not _REKTION_FORMULA_RE.match(first_line):
        errors.append(
            f"{card_type}: back must not contain '+' as a word separator; "
            f"use a complete German sentence. Got: {first_line!r}"
        )

    # First character must be uppercase (German sentences start with capital)
    if first_line and first_line[0].islower():
        errors.append(
            f"{card_type}: back must start with a capital letter. Got: {first_line!r}"
        )

    return errors


def validate_card_output(card_data: dict) -> list[str]:
    """Validate one structured LLM card payload before StableID computation."""
    errors: list[str] = []
    card_type = card_data.get("card_type")

    if "stable_id" in card_data:
        errors.append("stable_id must not be provided by LLM; it is computed by the backend")

    if card_type not in {card_type.value for card_type in CardType}:
        errors.append(f"card_type must be one of {[card_type.value for card_type in CardType]}, got '{card_type}'")

    if not card_data.get("front"):
        errors.append("front is required")
    if not card_data.get("back"):
        errors.append("back is required")
    if not card_data.get("front_text"):
        errors.append("front_text is required")
    if not card_data.get("back_text"):
        errors.append("back_text is required")

    # Rektion and wo-/da- cards always require preposition + case.
    if card_type in _GOVERNMENT_CARD_TYPES:
        if not card_data.get("preposition"):
            errors.append(f"{card_type}: preposition is required")
        case = card_data.get("case")
        if not case:
            errors.append(f"{card_type}: case is required")
        elif case not in VALID_CASES:
            errors.append(f"{card_type}: case must be one of {VALID_CASES}, got '{case}'")

    # Production cards for governed verbs/adjectives carry preposition + case.
    # When either is present, both must be valid; and sense_hint + meaning_hint_ru
    # must describe only the sense for this specific pattern (Rule 7).
    if card_type in _GOVERNED_PRODUCTION_TYPES:
        preposition = card_data.get("preposition")
        case = card_data.get("case")
        has_preposition = bool(preposition)
        has_case = bool(case)
        if has_preposition != has_case:
            errors.append(
                f"{card_type}: preposition and case must both be present or both absent; "
                f"got preposition={preposition!r}, case={case!r}"
            )
        if has_case and case not in VALID_CASES:
            errors.append(f"{card_type}: case must be one of {VALID_CASES}, got '{case}'")
        if has_preposition:
            # Governed production card — must carry per-sense hints
            if not card_data.get("sense_hint"):
                errors.append(f"{card_type}: sense_hint is required for governed production cards")
            if not card_data.get("meaning_hint_ru"):
                errors.append(f"{card_type}: meaning_hint_ru is required for governed production cards")

    # Rektion cards for governed verbs/adjectives must also carry per-sense hints.
    _REKTION_TYPES = {CardType.VERB_REKTION.value, CardType.ADJ_REKTION.value}
    if card_type in _REKTION_TYPES:
        if not card_data.get("sense_hint"):
            errors.append(f"{card_type}: sense_hint is required")
        if not card_data.get("meaning_hint_ru"):
            errors.append(f"{card_type}: meaning_hint_ru is required")

    if card_type == CardType.VERB_REKTION.value:
        preposition = (card_data.get("preposition") or "").lower().strip()
        lemma = card_data.get("lemma", "")
        lemma_lower = lemma.lower()
        # For reflexive verbs like "sich gewöhnen", extract the base verb "gewöhnen"
        base_verb = lemma_lower.removeprefix("sich ").strip()
        verb_stem = base_verb[:-2] if base_verb.endswith("en") else base_verb
        # For separable verbs like "teilnehmen" → conjugated form splits into "nehme … teil".
        # Also strip common separable prefixes (ab, an, auf, aus, bei, durch, ein, fort,
        # her, hin, los, mit, nach, statt, teil, um, vor, weg, weiter, zu, zurück, zusammen)
        # and check whether the remaining base stem appears in the example.
        _SEP_PREFIXES = (
            "zurück", "zusammen", "weiter", "statt", "fort", "durch",
            "ab", "an", "auf", "aus", "bei", "ein", "her", "hin", "los",
            "mit", "nach", "teil", "um", "vor", "weg", "zu",
        )
        base_without_prefix = base_verb
        for _pfx in _SEP_PREFIXES:
            if base_verb.startswith(_pfx) and len(base_verb) > len(_pfx):
                base_without_prefix = base_verb[len(_pfx):]
                break
        inner_stem = base_without_prefix[:-2] if base_without_prefix.endswith("en") else base_without_prefix

        # --- Fix: Reject non-preposition government values ---
        # A preposition must be a real German preposition. Values like "keine", "nicht",
        # determiners, adverbs, or other words are hallucinations and must be rejected.
        if preposition and preposition not in VALID_GERMAN_PREPOSITIONS:
            errors.append(
                f"verb_rektion: '{preposition}' is not a valid German preposition "
                f"(hallucinated government). Only real prepositions that govern a case are allowed."
            )

        # Reject verb_rektion where the preposition is merely the verb's separable prefix,
        # not a real governed preposition. E.g. "mitteilen" starts with "mit" and "mit" is
        # in _SEP_PREFIXES → "mit + Dativ" is a false governance pattern.
        if (
            preposition
            and preposition in _SEP_PREFIXES
            and base_verb.startswith(preposition)
            and len(base_verb) > len(preposition)
        ):
            errors.append(
                f"verb_rektion: preposition '{preposition}' is the separable prefix of "
                f"'{lemma}', not a governed preposition"
            )

        example = card_data.get("target_sentence_de", "")
        example_lower = example.lower()

        # Check that the example sentence actually contains a form of the verb.
        # We use several fallback checks in order of specificity:
        #   1. Full lemma (e.g. "warten" in "Er will warten auf...")
        #   2. Base verb without reflexive prefix (e.g. "warten" for "sich warten")
        #   3. Verb stem (e.g. "wart" for "warten" → catches "warte", "wartet", etc.)
        #   4. Inner stem after stripping separable prefix (e.g. "nehm" for "teilnehmen")
        #   5. Minimum 3-char prefix of base verb (broadest fallback — catches short stems)
        min_prefix = base_verb[:3] if len(base_verb) >= 3 else base_verb
        if example and lemma and (
            lemma_lower not in example_lower
            and base_verb not in example_lower
            and verb_stem not in example_lower
            and (len(inner_stem) < 3 or inner_stem not in example_lower)
            and (len(min_prefix) < 3 or min_prefix not in example_lower)
        ):
            errors.append(f"verb_rektion: example must contain the verb '{lemma}'")

    if card_type in (CardType.VERB_WO_QUESTION.value, CardType.VERB_DA_WORD.value):
        obj_ref = card_data.get("object_reference_type")
        if obj_ref not in WO_DA_VALID_OBJECT_TYPES:
            errors.append(f"{card_type}: object_reference_type must be 'thing' or 'abstract', got '{obj_ref}'")

    # Sentence back validation: no "+" separator, must start uppercase
    if card_type in _SENTENCE_BACK_CARD_TYPES:
        errors.extend(_check_sentence_back(card_type, card_data.get("back", "")))

    if card_type == CardType.NOUN_ARTICLE_PLURAL.value:
        article = card_data.get("article")
        if article not in VALID_ARTICLES:
            errors.append(f"noun_article_plural: article must be der/die/das, got '{article}'")
        if not card_data.get("plural"):
            errors.append("noun_article_plural: plural form is required")

    if card_type == CardType.NOUN_COLLOCATION.value and not card_data.get("collocation_text"):
        errors.append("noun_collocation: collocation_text is required")

    if card_type == CardType.NOUN_COLLOCATION.value:
        front = card_data.get("front", "")
        back = card_data.get("back", "")
        # Front and back must both be short phrases, not full sentences.
        # A full sentence is identified by ending with sentence-terminal punctuation
        # (period, exclamation mark, question mark) AFTER stripping whitespace,
        # AND being longer than a typical phrase (> 6 words is a heuristic).
        def _looks_like_sentence(text: str) -> bool:
            stripped = text.strip()
            if not stripped:
                return False
            ends_with_terminal = stripped[-1] in ".!?"
            word_count = len(stripped.split())
            return ends_with_terminal and word_count > 6

        if _looks_like_sentence(front):
            errors.append(
                "noun_collocation: front must be a short phrase/collocation, not a full sentence. "
                f"Got: {front!r}"
            )
        if _looks_like_sentence(back):
            errors.append(
                "noun_collocation: back must be a short phrase/collocation, not a full sentence. "
                f"Got: {back!r}"
            )

        # Mismatch warning: sentence-like front paired with phrase-like back
        # (catches the common LLM error of providing a sentence prompt for a phrase answer)
        front_is_sentence = front.strip().endswith((".","!","?")) and len(front.strip().split()) > 3
        back_is_phrase = not back.strip().endswith((".","!","?")) or len(back.strip().split()) <= 6
        if front_is_sentence and back_is_phrase:
            warnings = card_data.get("warnings")
            if isinstance(warnings, list):
                warnings.append(
                    "noun_collocation: front looks like a full sentence while back looks like a phrase — "
                    "use matching register (phrase→phrase)"
                )

    return errors
