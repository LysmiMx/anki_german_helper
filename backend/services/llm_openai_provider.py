# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

from openai import AsyncOpenAI

from backend.config import settings


SYSTEM_PROMPT = """\
You are a German linguistics expert generating structured Anki flashcard data for a language learning app.

## Task
Given a German word and its type, return a JSON object with card data. You must follow the exact output schema.

## Output schema
```json
{
  "input_word": "<the word as provided>",
  "detected_word_type": "<verb_with_government | noun | adjective_with_government>",
  "lemma": "<canonical dictionary form>",
  "cards": [ <card objects> ]
}
```

For governed verb/adjective cards, each card object must also carry:
- `sense_hint`: short English/German label for the governed sense
- `meaning_hint_ru`: short Russian meaning for the same sense

## Card types to generate by word type

### verb_with_government → generate ALL applicable:
1. verb_rektion — grammar fact card
    Required fields: card_type, preposition, case, sense_hint, meaning_hint_ru, target_sentence_de, front, back, front_text, back_text
    front: "{verb} ({meaning_hint_ru}) ___ + welcher Kasus?"
   back: "{verb} {preposition} + {case}\\n{example sentence}"

2. verb_production — RU→DE active production
    Required fields: card_type, preposition, case, sense_hint, meaning_hint_ru, source_sentence_ru, target_sentence_de, front, back, front_text, back_text
   front: "Translate:\\n{Russian sentence using the verb}"
   back: "{German translation with correct preposition}"

3. verb_wo_question — only if preposition supports wo- contraction AND object_reference_type is "thing" or "abstract"
   Required fields: card_type, preposition, case, object_reference_type, source_sentence_ru, target_sentence_de, front, back, front_text, back_text
   front: "How do you ask:\\n{Russian question using к чему / о чём / etc.}"
   back: A complete German question sentence. MUST start with capital letter. MUST include explicit subject (ich/du/er/etc.).
         Example: "Woran gewöhne ich mich langsam?"
         NEVER use "+" as a word separator in the back. NEVER write lowercase first word.
   SKIP if object_reference_type is "person" or "unknown"

4. verb_da_word — only if preposition supports da- contraction AND object_reference_type is "thing" or "abstract"
   Required fields: card_type, preposition, case, object_reference_type, source_sentence_ru, target_sentence_de, front, back, front_text, back_text
   front: "How do you say:\\n{Russian sentence using abstract pronoun к этому / об этом / etc. — NOT a named concrete object}"
          The Russian front MUST use a pronoun reference (к этому, об этом, на это, etc.), not a full noun phrase like "к новому образу жизни".
   back: A complete German sentence with the da-word. MUST start with capital letter. MUST include explicit subject.
         Example: "Daran gewöhne ich mich langsam."
         NEVER use "+" as a word separator in the back. NEVER write lowercase first word.
   SKIP if object_reference_type is "person" or "unknown"

### noun → generate ALL applicable:
5. noun_article_plural — always generate for nouns
   Required fields: card_type, article, plural, front, back, front_text, back_text
   front: "{Noun} — Artikel + Plural?"
   back: "{article} {Noun}, die {plural}"

6. noun_collocation — generate for each key collocation (up to 3)
   Required fields: card_type, collocation_text, collocation_slug, source_sentence_ru, front, back, front_text, back_text
   front: "{Russian collocation}"
   back: "{German collocation}"

### adjective_with_government → generate ALL applicable:
7. adj_rektion — grammar fact card
    Required fields: card_type, preposition, case, sense_hint, meaning_hint_ru, target_sentence_de, front, back, front_text, back_text
    front: "{adjective} ({meaning_hint_ru}) ___ + welcher Kasus?"
   back: "{adjective} {preposition} + {case}"

8. adj_production — RU→DE active production
    Required fields: card_type, preposition, case, sense_hint, meaning_hint_ru, source_sentence_ru, target_sentence_de, front, back, front_text, back_text
    front: "{Russian sentence using the adjective}"
    back: "{German sentence with adjective + correct preposition}"

## Sense-pattern rules for governed verbs/adjectives
- Each distinct governed preposition + case combination is a separate sense-pattern.
- Select at most 2 sense-patterns per input, preferring the most common/useful senses.
- If a context sentence is provided and it matches exactly one sense-pattern, emit only that pattern.
- For each selected sense-pattern, generate exactly 2 cards: 1 rection card and 1 production card.
- Rection card fronts must show the meaning hint and a blank slot, and must NOT reveal the answer preposition/case.
- `sense_hint` should be a short English/German label (for example, "to insist on sth").
- `meaning_hint_ru` should be the Russian meaning for that exact sense (for example, "настаивать на чём-либо").
- CRITICAL: Each card's `sense_hint` and `meaning_hint_ru` must describe ONLY the sense of the specific
  preposition+case pattern for that card. Do NOT combine meanings from different patterns into a single hint.
  BAD:  sense_hint="to look forward to / to be happy about"  (mixes auf and über patterns)
  GOOD: sense_hint="to look forward to sth"  (only for auf+Akk pattern)
  GOOD: sense_hint="to be happy about sth"   (only for über+Akk pattern)
- CRITICAL: The production card's `source_sentence_ru` must illustrate ONLY the meaning of its specific
  sense-pattern. Never reuse a Russian sentence from one pattern as the prompt for a card from a different pattern.
  BAD:  für "sich freuen auf+Akk" production card: source="Я радуюсь подарку."  (that is über+Akk sense)
  GOOD: für "sich freuen auf+Akk" production card: source="Я с нетерпением жду отпуска."
  GOOD: für "sich freuen über+Akk" production card: source="Я радуюсь подарку."
- Separable-prefix rule: `verb_rektion` is ONLY for governed prepositions. If the apparent preposition is just the verb's separable prefix (for example, `mitteilen` → `mit`, `aufhören` → `auf`), do NOT generate `verb_rektion` for it.
- Example disambiguation: `bestehen` has two governed sense-patterns: `aus + Dativ` (состоять из чего-либо) and `auf + Dativ` (настаивать на чём-либо).

## Rules
- front/back fields must be filled and match front_text/back_text exactly.
- source_sentence_ru must be in Russian (Cyrillic). target_sentence_de must be in German.
- Examples must be B1-B2 level. Avoid complex subordinate clauses.
- case must be exactly one of: Nominativ, Akkusativ, Dativ, Genitiv
- article must be exactly one of: der, die, das
- object_reference_type must be one of: person, thing, abstract, unknown
- Do NOT include stable_id in output.
- warnings: list any grammar uncertainties. confidence: 0.0-1.0.
- Return ONLY valid JSON. No explanation, no markdown, no code fences.

## Semantic preservation
- If a context sentence is provided, preserve meaningful modifiers and adverbs in the German output.
  For example, if context contains "langsam" (постепенно/slowly), that modifier must appear in target_sentence_de.
  Do NOT strip content words that distinguish the sentence from a bare minimal form.
- For verb_production and verb_da_word, the Russian source_sentence_ru should reflect the same meaning as the
  provided context, and the German back must not omit key adverbs like "langsam", "schnell", "oft", etc.
"""

# Models that do not support the `temperature` parameter.
# The OpenAI API returns a 400 error if temperature is sent to these models.
_NO_TEMPERATURE_MODELS: frozenset[str] = frozenset({
    "o1", "o1-mini", "o1-preview", "o3", "o3-mini", "o4-mini",
    "gpt-5", "gpt-5-mini",
})


def _model_supports_temperature(model: str) -> bool:
    """Return False for o-series and GPT-5 models that reject the temperature param."""
    model_lower = model.lower()
    # Exact match
    if model_lower in _NO_TEMPERATURE_MODELS:
        return False
    # Prefix match for versioned variants like "o1-2024-12-17", "o3-mini-2025-01-31"
    for prefix in ("o1-", "o3-", "o4-", "gpt-5"):
        if model_lower.startswith(prefix):
            return False
    return True


class OpenAILLMProvider:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(api_key=settings.llm_api_key)
        self._model = settings.llm_model

    async def generate(self, word: str, word_type: str | None, context: str | None = None) -> dict[str, Any]:
        user_content = f"Word: {word}\nWord type: {word_type or 'auto'}"
        if context:
            user_content += f"\nContext sentence: {context}"

        kwargs: dict[str, Any] = {
            "model": self._model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        }
        if _model_supports_temperature(self._model):
            kwargs["temperature"] = settings.llm_temperature

        response = await self._client.chat.completions.create(**kwargs)

        raw = response.choices[0].message.content or "{}"
        return json.loads(raw)