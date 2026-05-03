# API Documentation (API.md)

## 1. Purpose
API.md defines all HTTP contracts between frontend↔backend and between local Bridge↔backend for the German Anki Helper.

## 1.1 Documentation Authority
This root-level API doc is authoritative for HTTP behavior. Older planning files under `.sisyphus/` are non-authoritative and must not override the current Approve/Send, Bridge, delivery, or readiness contracts.

## 2. MVP Scope
- **Backend API**: word input, card generation jobs, review/approval, delivery queue, recipient status.
- **Local Anki Bridge API**: polling pending cards, reporting import results.

## 3. Shared Conventions
- **Base URL**: `https://{backend-host}/api/v1`
- **Auth**: Bearer token in `Authorization` header for all endpoints.
- **Content-Type**: `application/json`
- **Timestamps**: ISO 8601
- **Card stable ID format**: `de_{word_type}_{card_type}_{lemma}_{key_attrs}` using ASCII slug normalization (e.g., `de_verb_rektion_warten_auf_akk`, `de_adj_rektion_abhaengig_von_dat`)

## 4. Backend API

### 4.1 Create Session
- **Endpoint**: `POST /sessions`
- **Description**: Create a study session / batch for Focused Session Mode or Live Mode.
- **Request**:
```json
{
  "mode": "focused_session"
}
```
- **Response (201 Created)**:
```json
{
  "session_id": "sess-1",
  "status": "open"
}
```

### 4.2 Word Input
- **Endpoint**: `POST /sessions/{session_id}/inputs`
- **Description**: Submit one or more input items for card generation. Each item has its own context and optional word type override.
- **Request**:
```json
{
  "items": [
    {
      "word": "warten",
      "context": "Ich warte auf den Bus.",
      "word_type": "verb_with_government"
    },
    {
      "word": "Antrag",
      "context": "einen Antrag stellen",
      "word_type": "noun"
    },
    {
      "word": "abhängig",
      "context": "abhängig von seinen Eltern",
      "word_type": "adjective_with_government"
    }
  ]
}
```
`word_type` may be `auto` or a concrete per-item override.

- **Response (202 Accepted)**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "session_id": "sess-1",
  "status": "queued"
}
```
- **Errors**: 400 (empty items list), 422 (unsupported item word type)

### 4.3 Generation Job Status
- **Endpoint**: `GET /inputs/{job_id}`
- **Description**: Poll the status of a generation job.
- **Response (200 OK)**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed_with_errors",
  "cards": [
    {
      "card_id": "uuid-1",
      "session_id": "sess-1",
      "stable_id": "de_verb_rektion_warten_auf_akk",
      "review_status": "needs_review",
      "card_type": "verb_rektion"
    }
  ],
  "item_errors": [
    {
      "input_item_id": "item-2",
      "error": "malformed_generation"
    }
  ]
}
```
*Note: See [CARD_TYPES.md](./CARD_TYPES.md) for detailed card type definitions and templates.*

Job statuses: `queued`, `processing`, `completed`, `completed_with_errors`, `failed`. A malformed item must not fail the whole batch when other items are valid.

- **Errors**: 404 (job not found)

### 4.4 Review Queue
- **Endpoint**: `GET /sessions/{session_id}/cards?review_status=needs_review`
- **Description**: List session-scoped cards awaiting owner review. `GET /cards?session_id={session_id}&review_status=needs_review` is also acceptable if the implementation uses a flat cards endpoint.
- **Response (200 OK)**:
```json
{
  "cards": [
    {
      "card_id": "uuid-1",
      "session_id": "sess-1",
      "stable_id": "de_verb_rektion_warten_auf_akk",
      "front": "warten ___ + welcher Kasus?",
      "back": "warten auf + Akkusativ\nIch warte auf den Bus.",
      "review_status": "needs_review"
    }
  ]
}
```

### 4.5 Card Approval / Rejection
- **Endpoint**: `PATCH /cards/{card_id}`
- **Description**: Approve or reject a generated card. Approval only confirms card quality; it does not create delivery records.
- **Request**:
```json
{
  "action": "approve",
  "front": "optional edited front",
  "back": "optional edited back"
}
```
- **Response (200 OK)**:
```json
{
  "card_id": "uuid-1",
  "review_status": "approved"
}
```
- **Errors**: 404 (card not found), 409 (invalid review transition)

### 4.6 Bulk Approval
- **Endpoint**: `POST /cards/bulk-approve`
- **Description**: Approve multiple cards at once. Bulk approval only confirms card quality; it does not create delivery records.
- **Request**:
```json
{
  "card_ids": ["uuid-1", "uuid-2"]
}
```
- **Response (200 OK)**:
```json
{
  "approved": ["uuid-1", "uuid-2"],
  "failed": []
}
```

### 4.7 Send Approved Cards
- **Endpoint**: `POST /sessions/{session_id}/send`
- **Description**: Owner selects recipients and creates per-recipient delivery records for approved cards. This is the only operation that inserts cards into the delivery queue.
- **Request**:
```json
{
  "card_ids": ["uuid-1", "uuid-2"],
  "recipient_ids": ["rec-owner", "rec-friend"]
}
```
- **Response (202 Accepted)**:
```json
{
  "session_id": "sess-1",
  "created_delivery_records": 4,
  "delivery_status_summary": "pending"
}
```

If `card_ids` contains any card that is not `approved`, the endpoint returns `409` and creates no delivery records.

### 4.8 Settings
- **Endpoint**: `GET /settings`
- **Description**: Get owner settings.

- **Endpoint**: `PATCH /settings`
- **Description**: Update owner settings such as username, default deck metadata, language of explanations, and example difficulty. MVP does not include card type toggles. `import_mode` is not an MVP setting; Bridge polling with claim leases is the only import mode.

### 4.9 Recipients
- **Endpoint**: `GET /recipients`
- **Description**: List configured recipients.
- **Response (200 OK)**:
```json
{
  "recipients": [
    {
      "recipient_id": "rec-1",
      "name": "Maxim",
      "target_deck_metadata": "Deutsch::Aktiver_Wortschatz",
      "bridge_status": "online",
      "bridge_last_seen_at": "2026-05-03T12:00:00Z",
      "anki_connect_status": "ok",
      "note_type_status": "ok",
      "deck_status": "ok",
      "actual_target_deck": "Deutsch::Aktiver_Wortschatz"
    }
  ]
}
```

- **Endpoint**: `POST /recipients`
- **Description**: Create a recipient.

- **Endpoint**: `PATCH /recipients/{recipient_id}`
- **Description**: Update a recipient's display name, active flag, or default deck metadata. Actual import deck is controlled by the recipient's Bridge local `target_deck`.

- **Endpoint**: `DELETE /recipients/{recipient_id}`
- **Description**: Remove or deactivate a recipient from future sends.

### 4.10 Per-Recipient Delivery Status
- **Endpoint**: `GET /cards/{card_id}/delivery`
- **Description**: Get delivery status per recipient.
- **Response (200 OK)**:
```json
{
  "card_id": "uuid-1",
  "delivery": [
    {
      "recipient_id": "rec-1",
      "name": "Maxim",
      "status": "imported",
      "updated_at": "2026-05-03T12:00:00Z"
    }
  ]
}
```

### 4.11 Session Delivery Status
- **Endpoint**: `GET /sessions/{session_id}/delivery`
- **Description**: Delivery-screen endpoint. Returns all cards in a session with per-recipient delivery state and recipient readiness, so the UI does not need one request per card.
- **Response (200 OK)**:
```json
{
  "session_id": "sess-1",
  "recipients": [
    {
      "recipient_id": "rec-owner",
      "name": "Maxim",
      "bridge_status": "online",
      "anki_connect_status": "ok",
      "note_type_status": "ok",
      "deck_status": "ok",
      "actual_target_deck": "Deutsch::Aktiver_Wortschatz"
    }
  ],
  "cards": [
    {
      "card_id": "uuid-1",
      "stable_id": "de_verb_rektion_warten_auf_akk",
      "review_status": "approved",
      "delivery": [
        {
          "delivery_id": "deliv-1",
          "recipient_id": "rec-owner",
          "status": "imported",
          "updated_at": "2026-05-03T12:00:00Z"
        }
      ]
    }
  ]
}
```

### 4.12 Retry Failed Delivery
- **Endpoint**: `POST /cards/{card_id}/retry`
- **Description**: Re-queue a failed delivery for a recipient.
- **Request**:
```json
{
  "recipient_id": "rec-1"
}
```
- **Response (202 Accepted)**:
```json
{
  "status": "pending"
}
```
- **Errors**: 404, 409 (status is not failed)

Retry is manual. A `failed` delivery stays failed until this endpoint is called; the backend must not retry it indefinitely on every poll.

## 5. Local Anki Bridge API
The Bridge is a local service that calls the backend.

### 5.1 Bridge Authentication
- Bridge authenticates to the backend using a Bearer token configured at setup.
- Token is stored locally in the Bridge config.
- Each Bridge token belongs to exactly one recipient.
- Owner tokens and Bridge tokens are different token types.
- Backend determines the recipient from the Bridge token.

### 5.2 Report Bridge Readiness
- **Endpoint**: `POST /bridge/readiness`
- **Description**: Bridge reports setup/readiness on startup and periodically. The backend derives recipient from the Bridge token.
- **Request**:
```json
{
  "bridge_id": "bridge-owner-laptop",
  "anki_connect_status": "ok",
  "note_type_status": "ok",
  "deck_status": "ok",
  "actual_target_deck": "Deutsch::Aktiver_Wortschatz",
  "version": "0.1.0"
}
```

Bridge setup must check AnkiConnect, check/create note type `GermanAnkiHelperBasic`, check deck existence, load token config, and report readiness before claiming imports.

### 5.3 Claim Pending Deliveries
- **Endpoint**: `POST /bridge/claims`
- **Description**: Atomically claim pending cards for the recipient bound to the Bridge token. Claiming changes delivery records from `pending` to `importing` and creates a short lease to prevent duplicate imports.
- **Request**:
```json
{
  "bridge_id": "bridge-owner-laptop",
  "limit": 20,
  "lease_seconds": 300
}
```
- **Response (200 OK)**:
```json
{
  "lease_expires_at": "2026-05-03T12:05:00Z",
  "cards": [
    {
      "card_id": "uuid-1",
      "stable_id": "de_verb_rektion_warten_auf_akk",
      "note_type": "GermanAnkiHelperBasic",
      "fields": {
        "StableID": "de_verb_rektion_warten_auf_akk",
        "Front": "warten ___ + welcher Kasus?",
        "Back": "warten auf + Akkusativ\nIch warte auf den Bus.",
        "Source": "German Anki Helper sess-1",
        "Tags": "german-anki-helper verb-rektion"
      },
      "deck": "Deutsch::Aktiver_Wortschatz",
      "delivery_id": "deliv-1"
    }
  ]
}
```

Claim semantics:
- Only `pending` records or records with expired `importing` leases may be claimed.
- A non-expired claim must not be returned to another Bridge worker.
- Result reporting is accepted only for the claiming recipient and current delivery record.
- If a Bridge crashes, the lease expires and the record can be claimed again.

Bridge local config includes `target_deck`. `deck` from the backend is metadata/default for display; the Bridge local `target_deck` controls the actual Anki import. If backend metadata conflicts with local config, the Bridge should use local `target_deck` and report the actual deck; fail with `deck_mismatch` only if configured to fail closed.

### 5.4 Report Import Result
- **Endpoint**: `POST /bridge/results`
- **Description**: Bridge reports outcome for each card.
- **Request**:
```json
{
  "results": [
    {
      "delivery_id": "deliv-1",
      "card_id": "uuid-1",
      "stable_id": "de_verb_rektion_warten_auf_akk",
      "outcome": "imported",
      "error": null
    }
  ]
}
```
- **Response (200 OK)**:
```json
{
  "accepted": 1
}
```

`delivery_id` is the canonical key for matching results to delivery records. `card_id` and `stable_id` are included for validation/audit and must match the claimed delivery.

### 5.5 Bridge Duplicate Check
- Before calling AnkiConnect, Bridge checks if `StableID` already exists in Anki.
- If it exists, reports `duplicate_skipped` without attempting import.
- Uses AnkiConnect `findNotes` with Anki search syntax against the custom note type and field, for example `note:"GermanAnkiHelperBasic" StableID:de_verb_rektion_warten_auf_akk`.
- Same StableID means skip import and report `duplicate_skipped`; MVP does not automatically update existing Anki notes.

### 5.6 Bridge AnkiConnect Integration
- Bridge calls AnkiConnect on `http://localhost:8765`.
- Method: `addNote` with `modelName = "GermanAnkiHelperBasic"` and fields `StableID`, `Front`, `Back`, `Source`, `Tags`.
- Bridge setup must check whether the custom note type exists and create it if missing and safe. Standard `Basic` is not sufficient because it has no `StableID` field.
- If target deck is missing, reports `failed` with error `deck_missing`.
- If backend deck metadata conflicts with Bridge local `target_deck`, use the local deck and report `actual_target_deck`; report `deck_mismatch` only if the Bridge is configured to fail closed.

## 6. Status Transition Model
```
CardReviewStatus:
raw → generated (internal) → needs_review → approved
                              → rejected (terminal)
                              → generation_failed (terminal)

Send operation:
approved → Send → per-recipient delivery records

DeliveryStatus:
pending → importing → imported
pending → importing → failed → Retry → pending
pending → importing → duplicate_skipped
```

| State | Entity | Meaning |
| :--- | :--- | :--- |
| `raw` | Input | Initial word submission. |
| `generated` | Card | LLM has produced card data. |
| `needs_review` | Card | Card is ready for Owner review. |
| `approved` | Card | Owner confirmed card quality; no delivery records yet. |
| `rejected` | Card | Owner discarded card. |
| `generation_failed` | Card/InputItem | Generation or validation failed for this item/card. |
| `pending` | Delivery | Card is in queue for a Recipient's Bridge. |
| `importing` | Delivery | Bridge is attempting import. |
| `imported` | Delivery | Successfully added to local Anki. |
| `failed` | Delivery | Import failed (e.g., deck missing). |
| `duplicate_skipped` | Delivery | Card already exists in local Anki. |

## 7. Error Semantics
- `malformed_generation`: LLM returned unparseable output for an item. Job status = `completed_with_errors` if other items succeed, otherwise `failed`.
- `anki_connect_unavailable`: Bridge cannot reach AnkiConnect. Delivery status = `failed`; manual retry required.
- `deck_missing`: Target deck does not exist. Delivery status = `failed` with "deck not found".
- `deck_mismatch`: Backend deck metadata differs from Bridge local `target_deck` and local policy is fail-closed.
- `duplicate_card`: `stable_id` already in Anki. Delivery status = `duplicate_skipped`.
- `partial_batch_failure`: Independent status updates per card/recipient.

## 8. Future Notes (Non-MVP)
- Webhook push from backend to Bridge (currently pull-only).
- AnkiWeb direct write API (explicitly out of scope — no public API exists).
- Classroom/organization user management endpoints.
- `.apkg` export endpoint.

## 10. Security Constraints
- **AnkiWeb Passwords**: The system MUST NOT store or request AnkiWeb passwords.
- **Localhost Binding**: The local Bridge MUST bind to localhost only. It must never be exposed to the public internet.
- **No Public AnkiConnect**: The system MUST NOT require or encourage exposing AnkiConnect to the public internet.
- **Token Authentication**: All communication between the Local Anki Bridge and the backend MUST use secure token authentication.
- **No Direct Write**: The backend MUST NOT attempt to write directly to AnkiWeb. All card delivery MUST go through the local Bridge and Anki Desktop.

## 11. Traceability
- §9 (Anki Import architecture) → Bridge API design
- §11.4 (Import MVP scope) → delivery queue endpoints
- §11.5 (Delivery Statuses) → status fields in all responses
- §17 (Duplicates) → `stable_id`, `duplicate_skipped` logic
- §19.3 (Security) → token auth, localhost binding, no AnkiWeb password storage
