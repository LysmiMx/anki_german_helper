# Card Types and Business Rules (CARD_TYPES.md)

## 1. Purpose
CARD_TYPES.md defines the card templates generated for the German Anki Helper. It establishes the rules for card generation, validation, and the backend-computed stable identification scheme required for duplicate detection.

This root-level file is authoritative for card rules. Older duplicated planning text under `.sisyphus/` is non-authoritative.

## 2. MVP Scope
The MVP focuses on three core word domains to ensure high quality and immediate utility:
- **Verbs with Government**: training prepositions, cases, and pronominal forms.
- **Nouns**: focusing on article + plural memorization and key collocations.
- **Adjectives with Government**: training correct prepositional usage in context.

A total of 8 card types are supported.

## 3. Business Rules for Card Generation

### Rule 1 — Review Is Mandatory
LLM-generated cards MUST NOT be imported into Anki without explicit owner approval and an explicit Send action. The LLM can make mistakes with articles, cases, government, or example naturalness. Human verification is the primary safeguard for data quality.

`Approve` confirms card quality. `Send` selects recipients and creates per-recipient delivery records. A future `Approve & Send` shortcut is non-MVP; if added later, it must still execute those two technical operations.

### Rule 2 — One Focus per Card
Each card tests exactly one skill. Do not mix articles, plural forms, and collocations on a single card. Atomic cards ensure better retention and clearer feedback during reviews. (Note: Full SRS is out of scope for the app; cards are managed by Anki).

### Rule 3 — Examples Must Be Simple
Sentence examples should target B1-B2 level learners. Avoid complex subordinate clauses or obscure vocabulary. The goal is to illustrate the target grammar point clearly, e.g., "Ich warte auf den Bus."

### Rule 4 — Active Production Priority
Cards are designed to move words from passive recognition to active usage. Product default is Russian → German: Russian prompts, German answers, and German grammar checks. DE→RU recognition cards are NOT the primary strategy. Generated examples should not randomly mix English and Russian prompts.

### Rule 5 — Generation Conditions
Cards are triggered based on the detected (or manually selected) word type. Each type (verb, noun, adjective) produces a specific subset of the 8 card types.

### Rule 6 — Default Density (Anti-Spam)
For a batch of 10 words, the default output target is ~20 high-value cards, not 40. Optional card types are disabled by default and must be explicitly enabled.

**Default-enabled card types per word type:**
| Word Type | Default Types |
|---|---|
| `verb_with_government` | `verb_rektion`, `verb_production` |
| `noun` | `noun_article_plural`, `noun_collocation` |
| `adjective_with_government` | `adj_rektion`, `adj_production` |

**Optional card types (disabled by default):**
| Word Type | Optional Types | Enable When |
|---|---|---|
| `verb_with_government` | `verb_wo_question`, `verb_da_word` | User enables in card type settings, OR session is in extended/grammar-drill mode, OR user manually requests extra cards for a specific word |

### Rule 7 — Sense-Pattern Awareness for Governed Verbs/Adjectives
- Each distinct governed preposition + case combination is a separate sense-pattern.
- Select at most 2 sense-patterns per input, preferring the most common/useful senses.
- If a context sentence is provided and it matches exactly one sense-pattern, generate only that pattern.
- Each selected sense-pattern generates exactly 2 cards: 1 rection card and 1 production card.
- Rection card fronts must show the meaning hint and a blank slot, and must NOT reveal the answer preposition/case.
- `sense_hint` is a short English/German label for the sense.
- `meaning_hint_ru` is the Russian meaning for the exact sense.
- Separable-prefix rule: `verb_rektion` is only for governed prepositions. If the apparent preposition is just a separable prefix (e.g. `mitteilen` → `mit`, `aufhören` → `auf`), do NOT generate `verb_rektion` for it.
- Example: `bestehen` has two governed sense-patterns: `aus + Dativ` (состоять из чего-либо) and `auf + Dativ` (настаивать на чём-либо).

## 4. Card Types

### 4.1 Verb Rektion Card
- **Purpose**: Train verb government (preposition + case).
- **Triggers**: Word type = `verb_with_government`.
- **Front template**: `{verb} ({meaning_hint_ru}) ___ + welcher Kasus?`
- **Back template**: `{verb} {preposition} + {case}\n{simple example sentence}`
- **Example**:
  - **Front**: `warten (ждать чего-либо) ___ + welcher Kasus?`
  - **Back**: `warten auf + Akkusativ\nIch warte auf den Bus.`
- **Stable ID components**: `de_verb_rektion_{lemma}_{preposition}_{case_abbr}` (e.g., `de_verb_rektion_warten_auf_akk`)
- **Validation**: Preposition must be non-empty; Case must be one of Nominativ, Akkusativ, Dativ, Genitiv; Example must contain the verb.

### 4.2 Verb Production Card
- **Purpose**: Train RU→DE active production with correct government.
- **Triggers**: Word type = `verb_with_government`.
- **Front template**: `{Russian sentence using the verb}`
- **Back template**: `{German translation with correct preposition and case}`
- **Example**:
  - **Front**: `Translate:\nЯ жду автобус.`
  - **Back**: `Ich warte auf den Bus.`
- **Stable ID components**: `de_verb_production_{lemma}_{preposition}_{case_abbr}_h_{content_hash}` (e.g., `de_verb_production_warten_auf_akk_h_4f2a9c`)
- **Validation**: Russian sentence must reflect the target verb concept; German answer must use the correct preposition.

### 4.3 Wo-Question Card
- **Purpose**: Train question formation with `wo-` pronominal adverbs.
- **Triggers**: Word type = `verb_with_government` (preposition applicable to `wo-` form).
- **Default**: **Disabled** — opt-in via user settings, extended/grammar-drill session mode, or per-word manual request.
- **Front template**: `{Russian question prompt}`
- **Back template**: `{Correct German question sentence using wo-form}`
- **Example**:
  - **Front**: `How do you ask:\nЧего ты ждешь?`
  - **Back**: `Worauf wartest du?`
- **Stable ID components**: `de_verb_wo_question_{lemma}_{preposition}_{case_abbr}` (e.g., `de_verb_wo_question_warten_auf_akk`)
- **Validation**: `wo-` form must be grammatically correct; only generated for prepositions that support `wo-` contraction; `object_reference_type` must be `thing` or `abstract`; back must be a complete German sentence starting with a capital letter (no `+` word separator).
- **Business rule**: Generate only for inanimate or abstract object references. Do not generate wo-question cards for person-object or unknown-reference examples. Example distinction: `Worauf wartest du?` = what thing are you waiting for; `Auf wen wartest du?` = whom are you waiting for.

### 4.4 Da-Word Card
- **Purpose**: Train `da-` pronominal adverb usage (referring back to a thing).
- **Triggers**: Word type = `verb_with_government` (preposition applicable to `da-` form).
- **Default**: **Disabled** — opt-in via user settings, extended/grammar-drill session mode, or per-word manual request.
- **Front template**: `{Russian sentence with "that/it" reference}`
- **Back template**: `{Complete German sentence using da-form}`
- **Example**:
  - **Front**: `How do you say:\nЯ этого жду.`
  - **Back**: `Ich warte darauf.`
- **Stable ID components**: `de_verb_da_word_{lemma}_{preposition}_{case_abbr}` (e.g., `de_verb_da_word_warten_auf_akk`)
- **Validation**: `da-` form must be grammatically correct; only generated for prepositions that support `da-` contraction; `object_reference_type` must be `thing` or `abstract`; back must be a complete German sentence starting with a capital letter (no `+` word separator).
- **Business rule**: Generate only for inanimate or abstract object references. Do not generate da-word cards for person-object or unknown-reference examples.

### 4.5 Noun Article + Plural Card
- **Purpose**: Train article and plural form memorization.
- **Triggers**: Word type = `noun`.
- **Front template**: `{noun} — Artikel + Plural?`
- **Back template**: `{article} {noun}, {plural_article} {plural_form}`
- **Example**:
  - **Front**: `Antrag — Artikel + Plural?`
  - **Back**: `der Antrag, die Anträge`
- **Stable ID components**: `de_noun_article_plural_{lemma}` (e.g., `de_noun_article_plural_antrag`)
- **Validation**: Article must be der/die/das; Plural form must be provided.

### 4.6 Noun Collocation Card
- **Purpose**: Train common fixed expressions and collocations with the noun.
- **Triggers**: Word type = `noun` (triggered when LLM identifies a key collocation).
- **Front template**: `{Russian collocation or usage}`
- **Back template**: `{German collocation}`
- **Example**:
  - **Front**: `подать заявление`
  - **Back**: `einen Antrag stellen`
- **Stable ID components**: `de_noun_collocation_{lemma}_{collocation_slug}_h_{content_hash}` when needed to distinguish multiple valid prompts for the same collocation.
- **Validation**: Collocation must include the target noun; Translation prompt must be natural.

### 4.7 Adjective Rektion Card
- **Purpose**: Train adjective government (preposition + case).
- **Triggers**: Word type = `adjective_with_government`.
- **Front template**: `{adjective} ({meaning_hint_ru}) ___ + welcher Kasus?`
- **Back template**: `{adjective} {preposition} + {case}`
- **Example**:
  - **Front**: `abhängig (зависеть от кого-либо/чего-либо) ___ + welcher Kasus?`
  - **Back**: `abhängig von + Dativ`
- **Stable ID components**: `de_adj_rektion_{lemma}_{preposition}_{case_abbr}` (e.g., `de_adj_rektion_abhaengig_von_dat`)
- **Validation**: Preposition and case must be non-empty.

### 4.8 Adjective Production Card
- **Purpose**: Train RU→DE active production using adjective with correct government.
- **Triggers**: Word type = `adjective_with_government`.
- **Front template**: `{Russian sentence using the adjective}`
- **Back template**: `{German sentence with adjective + correct preposition + case}`
- **Example**:
  - **Front**: `Он зависит от своих родителей.`
  - **Back**: `Er ist von seinen Eltern abhängig.`
- **Stable ID components**: `de_adj_production_{lemma}_{preposition}_{case_abbr}_h_{content_hash}` (e.g., `de_adj_production_abhaengig_von_dat_h_a81d22`)
- **Validation**: German answer must include the adjective and correct prepositional phrase.

## 5. Stable ID Scheme Summary
Every card is assigned a unique Stable ID used for duplicate detection before import. The backend computes this ID after validating structured LLM output; the LLM must not return or control `stable_id`.
- **Format**: `de_{word_type}_{card_type}_{lemma}_{key_attrs}`
- **Lemma**: ASCII slug normalization.
- **word_type**: short form `verb`, `noun`, or `adj`, not the LLM input enum such as `verb_with_government`.
- **card_type**: template segment such as `rektion`, `production`, `article_plural`, `collocation`, `wo_question`, or `da_word`.
- **Key Attrs**: Grammar fact cards use grammar attributes, such as preposition + case abbreviation or article/plural. Production and collocation cards use grammar attributes plus a short backend-computed content hash from normalized Russian prompt and German answer/collocation text.
- **Scope**: Used by the Bridge for duplicate detection in local Anki. Backend delivery status is tracked by `delivery_id`, not by `stable_id` alone.

Normalization rule:

```text
lowercase
trim
ä → ae
ö → oe
ü → ue
ß → ss
spaces → _
remove/normalize punctuation where needed
```

Example: `abhängig von + Dativ` → `de_adj_rektion_abhaengig_von_dat`.

Duplicate update policy for MVP: same StableID means skip import and report `duplicate_skipped`. Existing Anki notes are not automatically updated.

## 6. LLM Output Schema
The LLM returns structured card data, not Stable IDs. The backend validates each item against this contract and computes `stable_id`.

```json
{
  "input_word": "warten",
  "detected_word_type": "verb_with_government",
  "lemma": "warten",
  "cards": [
    {
      "card_type": "verb_rektion",
      "preposition": "auf",
      "case": "Akkusativ",
      "sense_hint": "to wait for",
      "meaning_hint_ru": "ждать чего-либо",
      "object_reference_type": "thing",
      "source_sentence_ru": null,
      "target_sentence_de": "Ich warte auf den Bus.",
      "front_text": "warten (ждать чего-либо) ___ + welcher Kasus?",
      "back_text": "warten auf + Akkusativ\nIch warte auf den Bus.",
      "front": "warten (ждать чего-либо) ___ + welcher Kasus?",
      "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
      "warnings": [],
      "confidence": 0.92
    }
  ]
}
```

Allowed fields by card type: `preposition`, `case`, `sense_hint`, `meaning_hint_ru`, `article`, `plural`, `collocation_text`, `collocation_slug`, `object_reference_type`, `source_sentence_ru`, `target_sentence_de`, `front_text`, `back_text`, `warnings[]`, and `confidence`. `front`/`back` are rendered display fields; they are not enough by themselves for validation. The backend normalizes/validates any LLM-proposed `collocation_slug` before using it in StableID computation.

Malformed output for one item must not fail the whole batch. Valid items still enter review; item/card-level errors are recorded separately.

Strict JSON schema shape:

```json
{
  "type": "object",
  "required": ["input_word", "detected_word_type", "lemma", "cards"],
  "additionalProperties": false,
  "properties": {
    "input_word": { "type": "string", "minLength": 1 },
    "detected_word_type": {
      "type": "string",
      "enum": ["verb_with_government", "noun", "adjective_with_government"]
    },
    "lemma": { "type": "string", "minLength": 1 },
    "cards": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["card_type", "front", "back", "front_text", "back_text"],
        "additionalProperties": false,
        "properties": {
          "card_type": {
            "type": "string",
            "enum": [
              "verb_rektion",
              "verb_production",
              "verb_wo_question",
              "verb_da_word",
              "noun_article_plural",
              "noun_collocation",
              "adj_rektion",
              "adj_production"
            ]
          },
          "front": { "type": "string", "minLength": 1 },
          "back": { "type": "string", "minLength": 1 },
            "front_text": { "type": "string", "minLength": 1 },
            "back_text": { "type": "string", "minLength": 1 },
            "preposition": { "type": "string" },
            "case": { "type": "string", "enum": ["Nominativ", "Akkusativ", "Dativ", "Genitiv"] },
            "sense_hint": { "type": "string" },
            "meaning_hint_ru": { "type": "string" },
            "article": { "type": "string", "enum": ["der", "die", "das"] },
            "plural": { "type": "string" },
          "collocation_text": { "type": "string" },
          "collocation_slug": { "type": "string" },
          "object_reference_type": { "type": "string", "enum": ["person", "thing", "abstract", "unknown"] },
          "source_sentence_ru": { "type": ["string", "null"] },
          "target_sentence_de": { "type": ["string", "null"] },
          "warnings": { "type": "array", "items": { "type": "string" } },
          "confidence": { "type": "number", "minimum": 0, "maximum": 1 }
        }
      }
    }
  }
}
```

This schema intentionally has no `stable_id` field. For wo-/da-cards, `object_reference_type` must be `thing` or `abstract`; `person` and `unknown` must fail validation for those card types. For governed verb/adjective cards, `sense_hint` and `meaning_hint_ru` are required and must describe the exact governed sense being generated.

## 7. Word Type Detection
The LLM auto-detects the word type from input. Owners can manually override if detection is incorrect. Supported MVP types:
- `auto`
- `verb_with_government`
- `noun`
- `adjective_with_government`

Overrides are per input item, not per whole bulk request.

## 8. Anki Note Type
Bridge import uses a custom Anki note type:

```text
GermanAnkiHelperBasic
Fields:
- StableID
- Front
- Back
- Source
- Tags
```

The Bridge checks existing notes by `StableID` before `addNote`. Standard Anki `Basic` is not sufficient because it has no `StableID` field.

## 9. Future Notes (Non-MVP)
- Configurable card type selection per user (UI for enabling optional types like `verb_wo_question` and `verb_da_word`).
- Extended/grammar-drill session mode that auto-enables optional card types.
- Per-word manual request for extra card types.
- Audio/image card types.
- Card marketplace or social sharing features.
- Automatic CEFR level detection.
- DE→RU recognition as a secondary, optional strategy.
- Noun government cards such as `der Antrag auf + Akkusativ`, `das Interesse an + Dativ`, `der Grund für + Akkusativ`, and `der Einfluss auf + Akkusativ`.
- Manual conflict resolution or updating existing Anki notes when a duplicate StableID has better content.

## 10. Traceability
- **§6**: Word domains (Verbs, Nouns, Adjectives).
- **§7**: Active production priority.
- **§14**: Business Rules (Mandatory review, One focus, Simple examples).
- **§15**: All 8 Card Types and templates.
- **§17**: Stable ID scheme for duplicate detection.
- **§18**: User settings for card selection (future).
