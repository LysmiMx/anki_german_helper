# Requirements.md

# German Anki Helper — Business Requirements

## 1. Short Description

**German Anki Helper** is a tool for quickly creating Anki cards for German language learning during a study session.

The main goal of the product is to help the user and their study partner quickly turn German words they encounter into cards that train not only translation, but active usage: verb/adjective government, articles, plural forms, prepositions, cases, and context.

The product should support card generation during a session, manual review of the result, and subsequent delivery to the user and one study partner's Anki collections without manually sending files.

Current implementation authority lives in the root docs: `SPEC.md`, `API.md`, `CARD_TYPES.md`, `MVP_PLAN.md`, and `FRONTEND.md`. Historical planning files under `.sisyphus/` are non-authoritative.

---

## 2. Problem

When learning German, many words remain in the passive vocabulary: the user recognizes them while reading or listening, but cannot quickly and correctly use them in speech or writing.

Especially problematic areas:

- noun articles;
- plural forms;
- verb government;
- adjective government;
- prepositions and cases;
- fixed collocations;
- question forms with `wo-`;
- pronominal forms with `da-`;
- translating a Russian thought into a natural German phrase.

Regular cards in the format “German word → Russian translation” do not solve this problem well, because they do not force the learner to actively build a German phrase.

---

## 3. Product Goal

Create a convenient tool for German study sessions that allows the user to:

1. quickly add words and expressions during a session;
2. automatically generate grammar-focused cards;
3. review and edit cards before import;
4. import cards into the user's existing Anki deck;
5. deliver the same cards to a study partner without manually sending files;
6. use the tool both during dedicated vocabulary sessions and during regular study of learning material.

---

## 4. Main User Scenario

The main scenario is personal use during a group study session with a friend, without a teacher.

The users study German together. During the session, they encounter a word or intentionally look for words with useful grammar. The user adds the word to the app. The app generates cards. The users quickly review the result. After approval, the owner explicitly clicks Send, chooses recipients, and the cards are delivered to both participants' Anki collections.

Ideal flow:

```text
Encountered a word
→ added it to the app
→ received cards
→ reviewed them
→ approved selected cards
→ clicked Send
→ cards appeared in both users' Anki
```

---

## 5. Target Audience

### 5.1. Primary User

A German learner who:

- already has a noticeable passive vocabulary;
- wants to turn words into active usage;
- uses Anki;
- studies independently or with a friend;
- wants to quickly create cards during a study session.

### 5.2. Secondary User

The user's study partner, who:

- participates in the same study sessions;
- wants to receive the same cards;
- uses their own Anki account;
- does not want to manually import `.csv` or `.apkg` after every session.

---

## 6. Types of Learning Material

The product must support at least three types of German words and expressions.

### 6.1. Verbs with Government

Examples:

- `warten auf + Akkusativ`
- `sich erinnern an + Akkusativ`
- `teilnehmen an + Dativ`
- `abhängen von + Dativ`

Cards should train:

- the preposition;
- the case;
- Russian-to-German translation;
- question forms;
- `da-` / `wo-` forms, where applicable.

### 6.2. Nouns

Examples:

- `der Antrag, die Anträge`
- `die Entscheidung, die Entscheidungen`
- `das Verhältnis, die Verhältnisse`

Cards should train:

- the article;
- the plural form;
- frequent collocations;
- usage in simple context.

### 6.3. Adjectives with Government

Examples:

- `abhängig von + Dativ`
- `verantwortlich für + Akkusativ`
- `interessiert an + Dativ`

Cards should train:

- the preposition;
- the case;
- natural usage in a sentence;
- alternative, more natural German constructions, if they are important.

---

## 7. Learning Goal of the Cards

Cards should be aimed not at passive recognition, but at active production.

Bad format:

```text
warten → to wait
```

Good format:

```text
warten ___ + welcher Kasus?
→ warten auf + Akkusativ
```

```text
Translate:
I am waiting for an answer.
→ Ich warte auf die Antwort.
```

```text
How do you ask:
What are you waiting for?
→ Worauf wartest du?
```

---

## 8. Main Usage Modes

## 8.1. Live Mode — Word Encountered During a Session

Used during a regular session when a word appears naturally.

Requirements:

- the user can quickly add one word or expression;
- the app generates cards without lengthy manual input;
- the user can quickly approve, edit, or reject cards;
- approved cards can be immediately sent to Anki only after an explicit Send action.

Future shortcut: Live Mode may later offer `Approve & Send`, but technically it is still two operations: first approve the card quality, then create delivery records for selected recipients.

Example:

```text
Input: sich gewöhnen
Generated: sich gewöhnen an + Akkusativ
Cards:
- sich gewöhnen ___ + welcher Kasus?
- I am getting used to the new school. → Ich gewöhne mich an die neue Schule.
- What are you getting used to? → Woran gewöhnst du dich?
```

## 8.2. Focused Session Mode — Session for Active Vocabulary

The main usage mode.

The user and their friend intentionally collect words with useful grammar, discuss them, and add cards.

Requirements:

- bulk input of a word list;
- per-item context and word type override, because a focused list may mix verbs, nouns, and adjectives;
- generation of cards for all words;
- review queue;
- fast approve/edit/reject;
- sending the entire approved set to both participants' Anki collections.

Example:

```text
Input:
warten
sich erinnern
teilnehmen
sich interessieren
abhängig
Antrag
Entscheidung
```

## 8.3. Quick Capture Mode — Capturing Words During a Regular School Lesson

This is a non-MVP feature.

The user can quickly save a word and context during a regular lesson without being distracted by card generation.

Requirements:

- fast word input;
- optional context sentence;
- optional note;
- later processing;
- card generation after the lesson.

Example:

```text
Word: sich ergeben aus
Context: Das ergibt sich aus dem Text.
Note: useful for essays
```

---

## 9. Anki Import

## 9.1. Main Requirement

The product must add cards to the user's already existing Anki deck.

The user should not have to create a new deck or manually import a file every time.

Example target deck:

```text
Deutsch::Aktiver_Wortschatz
```

## 9.2. Import for Owner and Study Partner

The product must eventually support delivering cards to the user and one study partner. This is staged after the single-user local import slice.

Target UX:

```text
The user creates cards from a phone or laptop
→ selects recipients
→ clicks Send
→ cards enter each recipient's queue
→ each user's local Anki Bridge adds the cards to their Anki
```

## 9.3. Why a Backend Is Needed

Since AnkiWeb does not provide a proper public API for directly writing cards to an account, the product must use its own backend.

Delivery architecture:

```text
Browser / Phone
→ Backend
→ Pending card queue
→ Local Anki Bridge
→ Anki Desktop
→ AnkiWeb Sync
```

## 9.4. Fallback Export

The product may support fallback export:

- `.csv`;
- `.apkg`.

But the main scenario should not require manually sending files.

---

## 10. User Roles

The MVP does not need full teacher, class, or organization roles.

Two simple entities are enough:

### 10.1. Owner

The user who creates cards and starts generation.

### 10.2. Recipient

The user who receives approved cards into their own Anki deck.

A user can be both Owner and Recipient at the same time.

---

## 11. MVP Scope

The MVP must include only the functions necessary for personal use with a friend.

### 11.1. Word Input

The MVP must allow the user to:

- add one word;
- add a list of words;
- specify context per item, if needed;
- manually select the word type per item if auto-detection was wrong.

Bulk input must support mixed lists. The request model is a list of items, not one shared `word_type` for the whole request.

### 11.2. Card Generation

The MVP must generate cards for:

- verbs with government;
- nouns with article and plural form;
- adjectives with government.

### 11.3. Review

The MVP must allow the user to:

- review generated data;
- edit a card;
- approve a card;
- reject a card;
- approve multiple cards at once.

`Approve` means the owner confirmed the card quality. It does not create delivery records by itself.

### 11.4. Import

The MVP must support:

- importing into the current user's Anki through a local Anki Bridge / AnkiConnect;
- a backend card queue;
- delivering cards to a second user through that user's local Anki Bridge;
- displaying delivery status.

`Send` means the owner selected recipients and created per-recipient delivery records for already approved cards.

### 11.5. Delivery Statuses

For each recipient, the app must show a status:

- `pending` — cards are waiting for import;
- `importing` — the Bridge is currently trying to import the card;
- `imported` — cards were added to Anki;
- `failed` — import failed;
- `duplicate_skipped` — the card had already been added earlier.

`imported` is only a per-recipient delivery status. It must not be used as the overall card review status.

### 11.6. Sessions / Batches

Focused Session Mode is the main MVP use case. Generated cards must belong to a specific `Session` or batch so that one study session's review queue does not mix with unrelated cards.

Minimum entities:

```text
Session
  id
  owner_id
  status
  created_at

InputItem
  id
  session_id
  word
  context
  word_type_override

GeneratedCard
  id
  session_id
  input_item_id
  stable_id
  card_type
  front
  back
  review_status
```

---

## 12. Out of Scope for MVP

The MVP does not include:

- a full classroom system;
- teacher and student roles;
- a public platform;
- a card marketplace;
- direct import into AnkiWeb without a local client;
- storing AnkiWeb passwords;
- a mobile app;
- automatic Duden/Wiktionary parsing;
- advanced learning statistics;
- a full SRS inside the product;
- syncing review progress between users.
- Quick Capture Mode.

---

## 13. Non-MVP Features

Features that may be added later:

1. Quick Capture Mode for school lessons.
2. `.apkg` export for manually sharing a card set.
3. In-session quiz before importing into Anki.
4. Automatic verification of dictionary data against multiple sources.
5. Support for more than one study partner.
6. Session history.
7. Personal settings for card types.
8. Automatic CEFR level detection.
9. Card generation from text.
10. Importing words from PDFs, textbooks, or notes.
11. Noun government cards such as `der Antrag auf + Akkusativ`, `das Interesse an + Dativ`, `der Grund für + Akkusativ`.

---

## 14. Business Rules for Card Generation

### 14.1. Review Is Mandatory

Cards created by the LLM must not be imported without user approval.

Reason: the LLM may make mistakes in articles, cases, government, and naturalness of examples.

Approval and sending are separate operations:

```text
needs_review → approved → Send → per-recipient pending → imported/failed/duplicate_skipped
```

Cards must not enter a delivery queue immediately after approval unless the owner explicitly performs Send or a future `Approve & Send` shortcut that executes the same two technical steps.

### 14.2. One Focus per Card

Each card must test one specific skill.

Bad:

```text
der Antrag, die Anträge, einen Antrag stellen, Antrag auf etwas, beantragen...
```

Good:

```text
Antrag — Artikel + Plural?
→ der Antrag, die Anträge
```

Separately:

```text
to submit an application
→ einen Antrag stellen
```

### 14.3. Examples Must Be Simple

Examples must be simple enough to train the target word without overloading the user.

Bad:

```text
Angesichts der komplexen wirtschaftlichen Lage wartet das Unternehmen auf eine endgültige Entscheidung der zuständigen Behörde.
```

Good:

```text
Ich warte auf den Bus.
```

### 14.4. Active Production Is More Important Than Recognition

Priority should be given to cards in the following formats:

- RU → DE;
- product default is Russian → German;
- missing preposition;
- case selection;
- question form;
- contextual usage.

DE → RU cards may exist, but they should not be the main card type.

---

## 15. Card Types

## 15.1. Verb Rektion Card

Front:

```text
warten ___ + welcher Kasus?
```

Back:

```text
warten auf + Akkusativ
Ich warte auf den Bus.
```

## 15.2. Verb Production Card

Front:

```text
Translate:
I am waiting for the bus.
```

Back:

```text
Ich warte auf den Bus.
```

## 15.3. Wo-Question Card

Front:

```text
How do you ask:
What are you waiting for?
```

Back:

```text
Worauf wartest du?
```

## 15.4. Da-Word Card

Front:

```text
How do you say:
I am waiting for that.
```

Back:

```text
Ich warte darauf.
```

Wo-/da- cards are for inanimate or abstract object references, not people.

```text
Worauf wartest du? — What thing are you waiting for?
Auf wen wartest du? — Whom are you waiting for?
```

The generator must not create wo-/da- cards from examples where the prepositional object is a person.

## 15.5. Noun Article + Plural Card

Front:

```text
Antrag — Artikel + Plural?
```

Back:

```text
der Antrag, die Anträge
```

## 15.6. Noun Collocation Card

Front:

```text
to submit an application
```

Back:

```text
einen Antrag stellen
```

## 15.7. Adjective Rektion Card

Front:

```text
abhängig ___ + welcher Kasus?
```

Back:

```text
abhängig von + Dativ
```

## 15.8. Adjective Production Card

Front:

```text
He depends on his parents.
```

Back:

```text
Er ist von seinen Eltern abhängig.
```

---

## 16. Data Quality

The product must clearly distinguish between:

- data received from the LLM;
- data confirmed by the user;
- data verified against an external source;
- per-recipient delivery records already imported into Anki.

Card review statuses:

```text
raw
generated
needs_review
approved
rejected
generation_failed
```

Delivery statuses are separate and per recipient:

```text
pending
importing
imported
failed
duplicate_skipped
```

The UI may compute aggregate display labels such as `approved, 1/2 imported`, `approved, all imported`, or `approved, failed for Friend`.

---

## 17. Duplicates

The product must prevent adding the same card more than once.

Each card must have a stable internal ID.

Example:

```text
de_verb_rektion_warten_auf_akk
```

Before import, Anki Bridge must check whether the card has already been added.

If the card already exists, it must not be added again.

Stable IDs are computed by the backend after validating structured LLM output. The LLM must not be the source of truth for IDs.

Stable IDs must be specific enough not to collapse distinct valid cards. Rektion and article/plural cards can use grammar-based IDs. Production and collocation cards need a backend-computed content suffix/hash based on normalized Russian prompt and German answer/collocation text.

Stable ID normalization uses an ASCII slug:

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

Example:

```text
abhängig von + Dativ
→ de_adj_rektion_abhaengig_von_dat
```

Duplicate update policy for MVP: same StableID means skip import and report `duplicate_skipped`. Existing Anki notes are not updated automatically in MVP; manual conflict resolution or updating existing notes is a future feature.

---

## 18. User Settings

Minimum settings:

- user name;
- default target deck metadata;
- list of recipients;
- language of explanations;
- example difficulty level.

The Bridge local `target_deck` controls the actual import deck. MVP does not include card type toggles or an `import_mode` setting; Bridge polling/claiming is fixed.

Example:

```yaml
user: Maxim
target_deck: Deutsch::Aktiver_Wortschatz
example_level: B1-B2
card_types:
  - rektion
  - production
  - wo_question
  - da_word
recipients:
  - Maxim
  - Friend
```

---

## 19. Non-Functional Requirements

### 19.1. Speed

In the live scenario, card generation for one word must be fast enough not to interrupt the flow of the session.

Target UX:

```text
word input → generation → review
```

should feel like a fast interactive process, not like a separate heavy operation.

### 19.2. Reliability

If import fails for one user, cards must not be lost.

The system must preserve the pending state and allow retrying the import later.

### 19.3. Security

The product must not store AnkiWeb passwords.

The product must not require exposing AnkiConnect to the public internet.

The local Anki Bridge must use a token or another authorization mechanism to communicate with the backend.

Each Bridge token belongs to exactly one recipient. Owner auth tokens and Bridge tokens are different token types. The backend determines which recipient a Bridge may access from the token; a Bridge must not be able to request another recipient's pending cards by changing a `recipient_id` parameter.

The Bridge also has a local `target_deck` config. If the backend sends different deck metadata, the Bridge uses the local deck and reports `actual_target_deck`; `deck_mismatch` is reserved for an explicit fail-closed Bridge policy. The backend must not have unrestricted ability to write to arbitrary local decks.

### 19.4. Simplicity

The MVP must remain a tool for personal use, not a full platform.

Every new feature must be evaluated against the question:

```text
Does this help create and deliver useful cards faster during a study session?
```

If not, the feature is not part of the MVP.

---

## 20. MVP Success Criteria

The MVP is successful if the user can:

1. open the app from a laptop or phone;
2. add 10–20 German words during a session;
3. receive generated cards;
4. quickly review and fix mistakes;
5. send cards to themselves and one friend after the Owner-local slice works;
6. see that the cards appeared in Anki;
7. avoid manually sending `.csv` or `.apkg` files;
8. repeat the process in the next session without complex setup.

---

## 21. Main Risks

### 21.1. LLM Errors

The LLM may make mistakes in government, articles, cases, and naturalness of sentences.

Mitigation:

- mandatory review;
- confidence flags;
- later dictionary verification;
- ability to quickly edit cards.

### 21.2. Complexity of Anki Delivery

Since there is no public AnkiWeb API for writing cards, the system needs a backend + local bridge architecture.

Mitigation:

- do not try to write directly into AnkiWeb;
- use local Anki Desktop;
- keep a pending queue;
- support retry.

### 21.3. Product Overgrowth

There is a risk of turning a personal tool into a large educational platform.

Mitigation:

- MVP only for the user and a friend;
- no classes, roles, or public accounts;
- focus on fast card creation and delivery.

### 21.4. Overly Complex Cards

If cards are too long or overloaded, the user will stop reviewing them.

Mitigation:

- one focus per card;
- short sentences;
- simple examples;
- active production instead of theory.

---

## 22. MVP Summary

Minimum product:

```text
Web interface for word input
→ session / batch
→ LLM card generation
→ manual review
→ explicit Send to selected recipients
→ backend queue
→ local Anki Bridge
→ import into the Owner's Anki, then one study partner's Anki
```

Main use case:

```text
Study session with a friend
→ found useful words
→ generated grammar-focused cards
→ reviewed and approved them
→ sent them to both users' Anki
```

Main principle:

```text
A card should appear quickly, be grammatically useful, and get into both participants' Anki without unnecessary manual work.
```
