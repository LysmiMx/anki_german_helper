import pytest

from backend.domain.stable_id import compute_stable_id, content_hash, normalize_slug


def test_normalize_umlaut() -> None:
    assert normalize_slug("abhängig") == "abhaengig"
    assert normalize_slug("warten") == "warten"


def test_content_hash_is_six_hex_chars() -> None:
    assert len(content_hash("Ich warte auf den Bus.")) == 6


def test_verb_rektion_warten() -> None:
    sid = compute_stable_id("verb_rektion", "warten", preposition="auf", case="Akkusativ")
    assert sid == "de_verb_rektion_warten_auf_akk"


def test_adj_rektion_abhaengig() -> None:
    sid = compute_stable_id("adj_rektion", "abhängig", preposition="von", case="Dativ")
    assert sid == "de_adj_rektion_abhaengig_von_dat"


def test_production_different_prompts_different_hash() -> None:
    sid1 = compute_stable_id(
        "verb_production",
        "warten",
        preposition="auf",
        case="Akkusativ",
        source_sentence_ru="Я жду автобус.",
        target_sentence_de="Ich warte auf den Bus.",
    )
    sid2 = compute_stable_id(
        "verb_production",
        "warten",
        preposition="auf",
        case="Akkusativ",
        source_sentence_ru="Я жду ответа.",
        target_sentence_de="Ich warte auf die Antwort.",
    )
    assert sid1 != sid2
    assert "_h_" in sid1
    assert "_h_" in sid2


def test_production_same_prompt_same_hash() -> None:
    sid1 = compute_stable_id(
        "verb_production",
        "warten",
        preposition="auf",
        case="Akkusativ",
        source_sentence_ru="Я жду автобус.",
        target_sentence_de="Ich warte auf den Bus.",
    )
    sid2 = compute_stable_id(
        "verb_production",
        "warten",
        preposition="auf",
        case="Akkusativ",
        source_sentence_ru="Я жду автобус.",
        target_sentence_de="Ich warte auf den Bus.",
    )
    assert sid1 == sid2


def test_llm_stable_id_rejected() -> None:
    from backend.domain.card_types import validate_card_output

    errors = validate_card_output(
        {
            "card_type": "verb_rektion",
            "front": "warten ___ + welcher Kasus?",
            "back": "warten auf + Akkusativ",
            "front_text": "warten ___ + welcher Kasus?",
            "back_text": "warten auf + Akkusativ",
            "preposition": "auf",
            "case": "Akkusativ",
            "stable_id": "de_verb_rektion_warten_auf_akk",
        }
    )
    assert any("stable_id" in error for error in errors)


def test_unknown_card_type_raises() -> None:
    with pytest.raises(ValueError, match="Unknown card_type"):
        compute_stable_id("unknown", "warten")
