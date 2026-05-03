from typing import Any


def _resolve_hint(word_type: str | None) -> str | None:
    """Normalise a public-facing word_type hint to a base category for mock detection.

    ``word_type`` is the UI-facing simplified value: auto/verb/noun/adjective.
    Returns None (auto-detect) or a category string used by the mock.
    """
    if word_type in (None, "auto"):
        return None
    if word_type == "verb":
        return "verb"
    if word_type == "adjective":
        return "adjective"
    if word_type == "noun":
        return "noun"
    # Legacy internal values passed in tests that predate this refactor — keep working.
    if word_type in ("verb_with_government", "verb_without_government"):
        return "verb"
    if word_type in ("adjective_with_government", "adjective_without_government"):
        return "adjective"
    return None


class MockLLMProvider:
    async def generate(self, word: str, word_type: str | None, context: str | None = None) -> dict[str, Any]:
        del context
        normalized = word.lower().strip()
        hint = _resolve_hint(word_type)

        if normalized in ("sich gewöhnen", "sich gewohnen", "gewöhnen", "gewohnen"):
            # Known verb with government — detected regardless of hint, as long as hint allows verb
            if hint not in (None, "verb"):
                detected = f"{hint}_without_government" if hint == "adjective" else "verb_with_government"
            else:
                detected = "verb_with_government"
            return {
                "input_word": word,
                "detected_word_type": detected,
                "lemma": "sich gewöhnen",
                "cards": [
                    {
                        "card_type": "verb_rektion",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "object_reference_type": "thing",
                        "source_sentence_ru": None,
                        "target_sentence_de": "Ich gewöhne mich langsam an das neue Leben.",
                        "front_text": "sich gewöhnen ___ + welcher Kasus?",
                        "back_text": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
                        "front": "sich gewöhnen ___ + welcher Kasus?",
                        "back": "sich gewöhnen an + Akkusativ\nIch gewöhne mich langsam an das neue Leben.",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                    {
                        "card_type": "verb_production",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "object_reference_type": "thing",
                        "source_sentence_ru": "Я к этому постепенно привыкаю.",
                        "target_sentence_de": "Ich gewöhne mich langsam daran.",
                        "front_text": "Translate:\nЯ к этому постепенно привыкаю.",
                        "back_text": "Ich gewöhne mich langsam daran.",
                        "front": "Translate:\nЯ к этому постепенно привыкаю.",
                        "back": "Ich gewöhne mich langsam daran.",
                        "warnings": [],
                        "confidence": 0.92,
                    },
                    {
                        "card_type": "verb_wo_question",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": "К чему ты привыкаешь?",
                        "target_sentence_de": "Woran gewöhnst du dich?",
                        "front_text": "How do you ask:\nК чему ты привыкаешь?",
                        "back_text": "Woran gewöhnst du dich?",
                        "front": "How do you ask:\nК чему ты привыкаешь?",
                        "back": "Woran gewöhnst du dich?",
                        "warnings": [],
                        "confidence": 0.90,
                    },
                    {
                        "card_type": "verb_da_word",
                        "preposition": "an",
                        "case": "Akkusativ",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": "Я к этому постепенно привыкаю.",
                        "target_sentence_de": "Ich gewöhne mich langsam daran.",
                        "front_text": "How do you say:\nЯ к этому постепенно привыкаю.",
                        "back_text": "Ich gewöhne mich langsam daran.",
                        "front": "How do you say:\nЯ к этому постепенно привыкаю.",
                        "back": "Ich gewöhne mich langsam daran.",
                        "warnings": [],
                        "confidence": 0.90,
                    },
                ],
            }
        if normalized == "warten":
            return {
                "input_word": word,
                "detected_word_type": "verb_with_government",
                "lemma": "warten",
                "cards": [
                    {
                        "card_type": "verb_rektion",
                        "preposition": "auf",
                        "case": "Akkusativ",
                        "object_reference_type": "thing",
                        "source_sentence_ru": None,
                        "target_sentence_de": "Ich warte auf den Bus.",
                        "front_text": "warten ___ + welcher Kasus?",
                        "back_text": "warten auf + Akkusativ\nIch warte auf den Bus.",
                        "front": "warten ___ + welcher Kasus?",
                        "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                    {
                        "card_type": "verb_production",
                        "preposition": "auf",
                        "case": "Akkusativ",
                        "object_reference_type": "thing",
                        "source_sentence_ru": "Я жду автобус.",
                        "target_sentence_de": "Ich warte auf den Bus.",
                        "front_text": "Translate:\nЯ жду автобус.",
                        "back_text": "Ich warte auf den Bus.",
                        "front": "Translate:\nЯ жду автобус.",
                        "back": "Ich warte auf den Bus.",
                        "warnings": [],
                        "confidence": 0.92,
                    },
                ],
            }
        if normalized == "gehen":
            # Simple verb without government — returns verb_production only
            return {
                "input_word": word,
                "detected_word_type": "verb_without_government",
                "lemma": "gehen",
                "cards": [
                    {
                        "card_type": "verb_production",
                        "preposition": None,
                        "case": None,
                        "object_reference_type": "thing",
                        "source_sentence_ru": "Я иду домой.",
                        "target_sentence_de": "Ich gehe nach Hause.",
                        "front_text": "Translate:\nЯ иду домой.",
                        "back_text": "Ich gehe nach Hause.",
                        "front": "Translate:\nЯ иду домой.",
                        "back": "Ich gehe nach Hause.",
                        "warnings": [],
                        "confidence": 0.95,
                    }
                ],
            }
        if normalized == "abhängig":
            return {
                "input_word": word,
                "detected_word_type": "adjective_with_government",
                "lemma": "abhängig",
                "cards": [
                    {
                        "card_type": "adj_rektion",
                        "preposition": "von",
                        "case": "Dativ",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": None,
                        "target_sentence_de": "Er ist von seinen Eltern abhängig.",
                        "front_text": "abhängig ___ + welcher Kasus?",
                        "back_text": "abhängig von + Dativ",
                        "front": "abhängig ___ + welcher Kasus?",
                        "back": "abhängig von + Dativ",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                    {
                        "card_type": "adj_production",
                        "preposition": "von",
                        "case": "Dativ",
                        "object_reference_type": "abstract",
                        "source_sentence_ru": "Он зависит от своих родителей.",
                        "target_sentence_de": "Er ist von seinen Eltern abhängig.",
                        "front_text": "Он зависит от своих родителей.",
                        "back_text": "Er ist von seinen Eltern abhängig.",
                        "front": "Он зависит от своих родителей.",
                        "back": "Er ist von seinen Eltern abhängig.",
                        "warnings": [],
                        "confidence": 0.92,
                    },
                ],
            }
        if normalized == "antrag":
            return {
                "input_word": word,
                "detected_word_type": "noun",
                "lemma": "Antrag",
                "cards": [
                    {
                        "card_type": "noun_article_plural",
                        "article": "der",
                        "plural": "Anträge",
                        "source_sentence_ru": None,
                        "target_sentence_de": None,
                        "front_text": "Antrag — Artikel + Plural?",
                        "back_text": "der Antrag, die Anträge",
                        "front": "Antrag — Artikel + Plural?",
                        "back": "der Antrag, die Anträge",
                        "warnings": [],
                        "confidence": 0.95,
                    },
                    {
                        "card_type": "noun_collocation",
                        "collocation_text": "einen Antrag stellen",
                        "collocation_slug": "antrag_stellen",
                        "source_sentence_ru": "подать заявление",
                        "target_sentence_de": "einen Antrag stellen",
                        "front_text": "подать заявление",
                        "back_text": "einen Antrag stellen",
                        "front": "подать заявление",
                        "back": "einen Antrag stellen",
                        "warnings": [],
                        "confidence": 0.93,
                    },
                ],
            }
        # Default fallback: treat unknown words as verb with government
        return {
            "input_word": word,
            "detected_word_type": "verb_with_government",
            "lemma": word,
            "cards": [
                {
                    "card_type": "verb_rektion",
                    "preposition": "auf",
                    "case": "Akkusativ",
                    "object_reference_type": "thing",
                    "source_sentence_ru": None,
                    "target_sentence_de": f"Ich warte auf {word}.",
                    "front_text": f"{word} ___ + welcher Kasus?",
                    "back_text": f"{word} auf + Akkusativ",
                    "front": f"{word} ___ + welcher Kasus?",
                    "back": f"{word} auf + Akkusativ",
                    "warnings": [],
                    "confidence": 0.5,
                }
            ],
        }

