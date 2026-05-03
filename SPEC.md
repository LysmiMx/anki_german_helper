# Technical Specification (SPEC.md)

## 1. Purpose
This document defines the technical architecture, system components, and data flow for the German Anki Helper. It provides an authoritative reference for implementation, ensuring that the system remains secure, reliable, and focused on the grammar-oriented needs of German language learners.

## 1.1 Documentation Authority
The authoritative current docs are the root-level files: `requirements.md`, `SPEC.md`, `API.md`, `CARD_TYPES.md`, `FRONTEND.md`, and `MVP_PLAN.md`. Files under `.sisyphus/` are historical planning/evidence artifacts and must not override these root docs. If duplicated older wording conflicts with this document, this document wins for architecture and system behavior.

## 2. System Overview
The German Anki Helper is a specialized tool designed to facilitate fast, grammar-focused card generation during German study sessions. The system allows an **Owner** to input words, review AI-generated cards, and deliver them to the Owner and one study partner. Delivery is achieved through a pull-based architecture using a local service to ensure compatibility with Anki Desktop without compromising user security or exposing local services to the public internet.

## 3. MVP Components
The system is composed of the following core components:

*   **Web Frontend (Browser/Phone)**: A responsive web interface for word input (single or bulk), managing the review queue, and monitoring delivery status to recipients.
*   **Backend**: A REST API that orchestrates sessions, card generation, review state, explicit Send, per-recipient delivery records, settings, and recipient metadata.
*   **CardGenerationService**: A provider-agnostic service layer that interacts with an LLM to produce structured card data. The MVP supports one configured LLM provider. The backend validates the LLM output and computes `stable_id`; the LLM is not a source of truth for IDs.
*   **Session / Batch**: A study-session container that groups input items, generated cards, review, Send, and delivery status.
*   **Review Queue**: A session-scoped staging area in the backend that holds generated cards in a `needs_review` state until the Owner approves or rejects them.
*   **Delivery Queue (Pending Card Queue)**: A per-recipient storage area created only by an explicit Send action for approved cards. Cards wait here until claimed by a local Bridge.
*   **Local Anki Bridge**: A per-recipient local service that runs on the user's machine. It performs setup checks, claims pending delivery records, calls the local AnkiConnect API, imports into its local `target_deck`, and reports the success or failure of the import.
*   **AnkiConnect**: A third-party Anki Desktop add-on. The Bridge communicates with it via localhost to perform the actual card insertion.
*   **Anki Desktop + AnkiWeb Sync**: The final destination for cards. The system relies on Anki Desktop's built-in sync mechanism to propagate cards to AnkiWeb and other devices.

## 4. Data Flow
The following sequence describes the complete lifecycle of a card from input to Anki synchronization:

```text
Browser/Phone → Backend (REST API)
  → Session + InputItems
  → CardGenerationService (LLM)
  → Review Queue (needs_review)
  → Owner approves card quality (approved)
  → Owner clicks Send and selects recipients
  → Delivery Queue (pending, per recipient)
  → Local Anki Bridge claims pending records (importing lease)
  → Bridge checks StableID in local Anki
  → Bridge calls AnkiConnect (localhost)
  → Anki Desktop imports card
  → Bridge reports: imported / failed / duplicate_skipped
  → Backend updates per-recipient status
  → AnkiWeb Sync (Anki Desktop handles this automatically)
```

## 5. Review and Delivery Statuses
Review status and delivery status are separate models. A generated card has one review lifecycle. Each recipient has an independent delivery lifecycle.

### 5.1 CardReviewStatus
Cards transition through the following review states in the backend:

*   `raw`: Input received but not yet processed by the generation service.
*   `generated`: LLM has produced card data, but it has not been moved to the review queue.
*   `needs_review`: Card is visible in the Owner's review queue.
*   `approved`: Owner has confirmed the card's quality. This does not create delivery records by itself.
*   `rejected`: Owner has discarded the card. It is removed from the active workflow.
*   `generation_failed`: Generation or validation failed for this item/card.

### 5.2 DeliveryStatus (Per-Recipient)
Each recipient's progress is tracked independently for every sent card:

*   `pending`: Delivery record exists and is waiting for the recipient's Bridge to pull it.
*   `importing`: The Bridge has claimed the record and is attempting import.
*   `imported`: The Bridge confirmed that the card was successfully added to the local Anki collection.
*   `failed`: The Bridge reported an error during import (e.g., AnkiConnect was unreachable). Manual retry is required.
*   `duplicate_skipped`: The Bridge detected that the card already exists in the local Anki collection and skipped the import to prevent clutter.

Delivery records also store `claimed_by_bridge_id`, `claim_lease_expires_at`, `attempt_count`, and `last_error`. A Bridge changes a record from `pending` to `importing` only through an authenticated claim operation. Expired leases may be claimed again; non-expired leases must not be imported by another Bridge worker.

MVP retry semantics are manual:

```text
pending → importing → imported
pending → importing → failed
failed → Retry → pending
```

`failed` deliveries must not be retried indefinitely without explicit user action.

Aggregate UI labels are computed from review status plus delivery records, for example: `approved, 1/2 imported`, `approved, all imported`, `approved, failed for Friend`.

## 6. Session / Batch Model
Focused Session Mode is session-scoped. The review queue must not be a single global garbage bin.

Minimum model:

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

APIs should support session-scoped access such as `GET /sessions/{session_id}/cards` and `POST /sessions/{session_id}/send`, or at minimum `GET /cards?session_id=...`.

Minimum recipient readiness model:

```text
Recipient
  id
  display_name
  active
  default_deck_metadata
  bridge_last_seen_at
  bridge_status: never_seen | online | offline
  anki_connect_status: ok | unavailable | unknown
  note_type_status: ok | missing | create_failed | unknown
  deck_status: ok | missing | unknown
  actual_target_deck
```

Recipient readiness is not just name plus deck. The backend stores status reported by the Bridge so the UI can explain whether delivery is blocked by an offline Bridge, unavailable AnkiConnect, missing note type, or missing deck. Send may create pending delivery records for an offline recipient, but the UI must show that import cannot complete until readiness is restored.

## 7. LLM Output Contract
The LLM returns structured card data only. It must not return `stable_id`.

Minimum structured output per input item:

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
      "object_reference_type": "thing",
      "front_text": "warten ___ + welcher Kasus?",
      "back_text": "warten auf + Akkusativ\nIch warte auf den Bus.",
      "front": "warten ___ + welcher Kasus?",
      "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
      "warnings": [],
      "confidence": 0.92
    }
  ]
}
```

Allowed structured card fields include `preposition`, `case`, `article`, `plural`, `collocation_text`, `collocation_slug`, `object_reference_type`, `source_sentence_ru`, `target_sentence_de`, `front_text`, `back_text`, `warnings[]`, and `confidence`. Arbitrary `front`/`back` strings alone are not enough for validation. `front` and `back` may be stored as rendered fields, but validation uses the structured fields. `object_reference_type` is required for `verb_wo_question` and `verb_da_word` and must be `thing` or `abstract`; the generator must not create wo-/da-cards for people or unknown references. The backend normalizes/validates any LLM-proposed slug before using it for StableID computation.

Malformed output for one item must not fail the whole batch. Other valid items should still enter review. Job statuses are:

```text
queued
processing
completed
completed_with_errors
failed
```

Item/card-level errors are separate from the overall job status.

## 8. Stable Card ID
To prevent duplicates and track delivery accurately, each card is assigned a **Stable Card ID**.
Format: `de_{word_type}_{card_type}_{lemma}_{key_attrs}`
Example: `de_verb_rektion_warten_auf_akk`
*   **word_type**: short form `verb`, `noun`, or `adj`, not the LLM input enum such as `verb_with_government`.
*   **card_type**: The specific card template segment (e.g., `rektion`, `production`, `article_plural`).
*   **lemma**: ASCII slug (lowercase, trimmed, German umlauts transliterated, spaces replaced by underscores, punctuation removed/normalized where needed).
*   **key_attrs**: Additional attributes that make the card unique.
Rektion and article/plural cards can use grammar-based keys such as preposition/case or article/plural. Production and collocation cards must include a backend-computed content suffix/hash derived from normalized Russian prompt plus German answer/collocation text, for example `de_verb_production_warten_auf_akk_h_4f2a9c`. Without that suffix, multiple valid production cards for the same lemma/preposition/case would collapse into false duplicates.
This ID is generated by the backend after validation. The LLM must never return or control `stable_id`.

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

## 9. Duplicate Prevention and Anki Note Type
The Local Anki Bridge is responsible for final duplicate detection. MVP uses a custom note type, not Anki's standard `Basic`, because standard `Basic` has no StableID field.

```text
GermanAnkiHelperBasic
Fields:
- StableID
- Front
- Back
- Source
- Tags
```

Before calling AnkiConnect `addNote`, the Bridge searches existing notes by `StableID`. If found, it reports `duplicate_skipped` to the backend and skips import. Same StableID means skip import in MVP; there is no automatic update of existing Anki notes. Manual conflict resolution / updating existing notes is future scope.

Bridge setup is part of MVP readiness. On startup and periodic readiness checks, the Bridge must:

```text
1. Verify AnkiConnect is reachable at localhost.
2. Check whether note type GermanAnkiHelperBasic exists.
3. Create the note type if missing and creation is safe/allowed.
4. Check whether local target_deck exists.
5. Report actual_target_deck and readiness statuses to the backend.
```

The docs do not assume the custom Anki note type already exists before Bridge setup.

## 10. Security Constraints
The following constraints are non-negotiable to ensure user privacy and system integrity:

*   **No AnkiWeb Passwords**: The system MUST NOT store or request AnkiWeb passwords.
*   **Localhost Only**: The local Bridge MUST bind to localhost only. It must never be exposed to the public internet.
*   **No Public AnkiConnect**: The system MUST NOT require exposing AnkiConnect to the public internet.
*   **Token Authentication**: All communication between the Local Anki Bridge and the backend MUST use secure token authentication.
*   **Recipient-Bound Bridge Tokens**: Each Bridge token belongs to exactly one recipient. Owner tokens and Bridge tokens are different token types. The backend derives the recipient from the Bridge token; a Bridge cannot access another recipient's pending cards by changing a request parameter.
*   **No Direct Write**: The backend MUST NOT attempt to write directly to AnkiWeb. All card delivery MUST go through the local Bridge and Anki Desktop.
*   **Deck Ownership**: The Bridge owns its local `target_deck` configuration and controls the actual import deck. Backend deck values are metadata/defaults for display and setup. If backend metadata differs from the Bridge local `target_deck`, the Bridge uses its local deck and reports `actual_target_deck`; `deck_mismatch` is reserved for an explicit fail-closed Bridge policy.

## 11. Reliability
The system uses a pull-based persistent queue to handle intermittent connectivity. If a Bridge is offline, cards remain in the `pending` state on the backend. Partial batch failures are handled gracefully; if one card in a batch fails to import, the Bridge reports the failure for that specific card while continuing to process the rest. Failed deliveries require manual retry and must not be retried forever automatically.

## 12. Architecture Decisions
The following decisions define the MVP architecture:

1.  **[MVP] Each recipient runs their own local Bridge instance.** This ensures that sensitive local data remains local.
2.  **[MVP] Bridge pulls from backend (pull-based, not push).** This allows the Bridge to work behind firewalls without complex networking.
3.  **[MVP] Bridge binds to localhost only.** This prevents unauthorized external access to the user's Anki collection.
4.  **[MVP] Backend never writes directly to AnkiWeb.** This avoids the security risks of handling AnkiWeb credentials.
5.  **[MVP] One configured LLM provider.** The system uses a provider-agnostic CardGenerationService contract for future flexibility.
6.  **[MVP] Owner-only review.** Only the user who initiated the session reviews and approves the cards.
7.  **[MVP-2] Per-recipient delivery status.** Success or failure for one user does not affect the status of the study partner.
8.  **[MVP] Best-effort batch delivery with partial failure preserved.** Errors are tracked at the individual card level.
9.  **[MVP] Token-based Bridge authentication.** Secure communication between local and remote components.
10. **[MVP] Stable Card IDs for duplicate detection.** A reliable way to identify cards across different environments.
11. **[MVP] Approve and Send are separate operations.** Approve confirms quality; only explicit Send creates delivery records for selected recipients. Bulk approve follows the same rule.
12. **[MVP] Custom Anki note type.** Duplicate detection uses `GermanAnkiHelperBasic.StableID`.

## 13. MVP Scope Boundary
### Staged MVP
*   **MVP-0: Single user local import.** One Owner generates, reviews, approves, and imports cards into the Owner's local Anki through the local Bridge and AnkiConnect. No backend delivery queue and no second recipient are required in this first slice.
*   **MVP-1: Backend queue + Owner Bridge.** Explicit Send creates delivery records for the Owner recipient. The Owner Bridge claims records, imports them, and reports delivery status.
*   **MVP-2: Second recipient delivery.** Add one study partner recipient with their own Bridge token, readiness, target deck, claim/import flow, and independent delivery status.

Multi-recipient delivery is not the first implementation slice. The architecture supports more recipients later, but MVP scope is personal use with one study partner only.

### In-Scope Across the Stages
*   Web frontend for input, review, explicit Send, and status.
*   Backend service with REST API, sessions, review state, and staged delivery queue.
*   Card generation for verbs with government, nouns with article/plural/collocations, and adjectives with government.
*   One LLM provider integration.
*   Local Bridge client for AnkiConnect integration and readiness reporting.

### Out-of-Scope (Deferred)
*   Native mobile applications.
*   Classroom, teacher, or organization management systems.
*   Direct AnkiWeb write capability.
*   Automatic dictionary verification (Duden/Wiktionary).
*   Advanced SRS or learning statistics within the app.
*   Quick Capture Mode for save-now-generate-later capture.
*   Card type toggles or personal card-type settings in MVP; generate the documented card types when validation conditions are met.

## 14. Future Notes
Future iterations may explore multi-language support, automated verification against authoritative dictionaries, noun government cards, manual duplicate conflict resolution, and Quick Capture Mode for saving words without immediate processing.

## 15. Traceability
This specification maps to the following sections of `requirements.md`:
*   **Anki Import**: §9, §21.2
*   **Roles**: §10
*   **MVP Scope**: §11, §22
*   **Out of Scope**: §12
*   **Data Quality**: §16
*   **Duplicates**: §17
*   **Non-Functional**: §19
*   **Risks**: §21
