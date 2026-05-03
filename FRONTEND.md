# Frontend Architecture and UI/UX

## 1. Purpose
FRONTEND.md defines all MVP frontend routes, screens, UI flows, state model, and UX guardrails for the German Anki Helper web application. This document serves as the single source of truth for the user interface and interaction design.

This root-level file is authoritative for UI behavior. Older planning text under `.sisyphus/` is non-authoritative.

## 2. MVP Scope
* **Web Application**: Accessible via browser on both laptop and phone.
* **Responsive Design**: UI adapts to screen size, prioritizing ease of use during study sessions.
* **Usage Modes**: Focus on Live Mode (fast, single word) and Focused Session Mode (bulk word lists).
* **Role Focus**: Primary UI is built for the Owner who manages the session.
* **Quick Capture Mode**: Explicitly NON-MVP (Future). In MVP, `/input` is Live Input: generate now, review now. Quick Capture means save now, generate later.
* **Native Apps**: No iOS or Android native apps in MVP.

## 3. Routes and Screens

| Route | Screen | Purpose | Key Elements |
| :--- | :--- | :--- | :--- |
| `/` | Home / Mode Select | Entry point to choose usage mode. | Mode selection buttons. |
| `/input` | Live Input | Add one word for immediate generation in Live Mode. | Word field, optional context field, word-type selector, "Generate" button. |
| `/input/bulk` | Bulk Input | Batch entry for multiple words (Focused Session). | Session creation, item list with per-item context and word-type override, "Generate All" button. |
| `/generate/:jobId` | Generation Progress | Real-time status of LLM card creation. | Job progress indicator, list of words with individual status badges. |
| `/review` | Review Queue | Owner reviews, edits, and approves generated cards for the current session. | List of cards, front/back preview, Approve/Edit/Reject actions, "Bulk Approve" button. |
| `/review/:cardId` | Card Editor | Detailed editing of a specific card before approval. | Editable Front/Back fields, grammar tag selection, "Save & Approve", "Reject". |
| `/delivery` | Delivery Status | Session-level tracking for sent cards. | Recipient readiness, per-card status badges, actual target deck, "Retry" for failed imports. |
| `/settings` | Settings | Configuration for personal use and Bridge defaults. | Username, default deck metadata, recipients list, Bridge token/setup status, language, difficulty level. |

## 4. UI Flows

### 4.1 Live Mode Flow (Fast Path)
This flow is optimized for when a single word is encountered naturally during a conversation or lesson.
1. **Home**: Select "Live Mode".
2. **Word Input**: Enter one word and optional context.
3. **Generate**: Click the generate button to start the LLM process.
4. **Generation Progress**: Wait a few seconds for completion.
5. **Review Queue**: See the generated cards; perform quick edits if needed.
6. **Approval**: Click "Approve" to confirm card quality.
7. **Send**: Select recipients and click "Send" to create delivery records.
8. **Delivery Status**: Confirm cards reach selected recipients' Anki collections. MVP-0 validates Owner local import first; MVP-2 adds the study partner.

### 4.2 Focused Session Mode Flow (Bulk Path)
This is the primary mode for dedicated vocabulary building sessions.
1. **Home**: Select "Focused Session Mode".
2. **Bulk Input**: Add items gathered during study. Each item may have its own context and word-type override (`auto`, `verb_with_government`, `noun`, or `adjective_with_government`).
3. **Generate All**: Trigger batch generation.
4. **Generation Progress**: Monitor progress across the entire list.
5. **Review Queue**: Systematically review all generated cards.
    * Use **Card Editor** for complex fixes.
    * Use **Bulk Approve** for cards that are perfect.
6. **Send Approved**: Trigger delivery for the entire batch.
7. **Delivery Status**: Monitor per-recipient import results and retry any failures.

### 4.3 Ideal End-to-End Flow
Following the requirement in §4:
* Encounter a word or list of words.
* Add them via `/input` or `/input/bulk`.
* Cards are generated and appear in `/generate/:jobId`.
* Owner verifies and approves them in `/review`.
* Owner selects recipients and clicks "Send".
* Backend creates per-recipient delivery records.
* Local Bridges pull pending cards, check StableID in Anki, import through AnkiConnect, and report results.
* Cards appear in selected recipients' Anki; status confirmed in `/delivery` from `GET /sessions/{session_id}/delivery`.

## 5. State Model

### 5.1 Card Review States
Display labels and behaviors for cards in the review lifecycle. See [SPEC.md](./SPEC.md#5-review-and-delivery-statuses) for state definitions.

| State | Display Label | Color/Badge | Available User Actions |
| :--- | :--- | :--- | :--- |
| `raw` | Queued | Grey | Cancel |
| `generated` | Generated | Blue | None (transition state) |
| `needs_review` | Needs Review | Yellow | Approve, Edit, Reject |
| `approved` | Approved | Green | Select recipients and click Send |
| `rejected` | Rejected | Red | None (terminal) |
| `generation_failed` | Generation Failed | Red | Retry generation for item |

### 5.2 Per-Recipient Delivery States
Displayed in the Delivery Status screen for each recipient. See [SPEC.md](./SPEC.md#52-deliverystatus-per-recipient) for definitions.

| State | Display Label | Color/Badge | Behavior |
| :--- | :--- | :--- | :--- |
| `pending` | Pending | Grey | Waiting for the local Bridge to pull data. |
| `importing` | Importing | Blue | Bridge is attempting import. |
| `imported` | Imported ✓ | Green | Successfully added to the recipient's Anki. |
| `failed` | Failed ✗ | Red | Error during import; "Retry" available. |
| `duplicate_skipped`| Already in Anki | Blue | Card already exists in deck; skipped. |

The UI may show aggregate labels such as `approved, 1/2 imported`, `approved, all imported`, or `approved, failed for Friend`.

### 5.3 Recipient Readiness States
The Delivery and Settings screens show readiness reported by each Bridge:

| Field | Values | UI Meaning |
| :--- | :--- | :--- |
| `bridge_status` | `never_seen`, `online`, `offline` | Whether the local Bridge has recently checked in. |
| `anki_connect_status` | `ok`, `unavailable`, `unknown` | Whether AnkiConnect is reachable locally. |
| `note_type_status` | `ok`, `missing`, `create_failed`, `unknown` | Whether `GermanAnkiHelperBasic` is ready. |
| `deck_status` | `ok`, `missing`, `unknown` | Whether the Bridge local `target_deck` exists. |
| `actual_target_deck` | string | The deck the Bridge will actually import into. |

Send may create pending records for an offline or not-yet-ready recipient, but the UI must show why delivery cannot complete yet.


### 5.4 Generation Job States
Displayed during the active generation phase.

| State | Display Label | UI Behavior |
| :--- | :--- | :--- |
| `queued` | Queued... | Loading spinner. |
| `processing` | Generating... | Individual progress bars per word. |
| `completed` | Done | Automatic redirect to `/review`. |
| `completed_with_errors` | Done with item errors | Redirect to `/review` and show item-level errors. |
| `failed` | Failed | Error message with "Retry Job" option. |

## 6. UX Guardrails
* **Interactive Speed**: The transition from input to review must feel immediate. Spinners and progress indicators are mandatory for any operation taking over 500ms.
* **No Hidden Actions**: Cards are never sent to Anki without explicit approval and explicit Send. The system is "Review-First" and "Send-Explicit" by design.
* **Non-Destructive Editing**: The owner can edit any generated content before approval. No LLM output is locked.
* **Offline Tolerance**: If a recipient's Bridge is offline, the status stays `pending`. The UI explains that the Bridge must be running to complete the import.
* **Minimal Distraction**: During an active session, navigation is restricted to keep the focus on the current word list.
* **Recipient Control**: The owner selects which recipients receive the current batch. In MVP-0 this is only the Owner; MVP-2 adds one study partner.
* **Session Context**: Review and delivery screens are scoped to the current session/batch by default.

## 7. Settings Screen Details
The settings screen manages the core configuration for both the Owner and the Delivery system:
* **Username**: The display name for the Owner.
* **Default Deck Metadata**: The backend's display/default deck path (e.g., `Deutsch::Aktiver_Wortschatz`). The Bridge local `target_deck` controls actual import.
* **Recipients**: A managed list of active recipients, Bridge tokens, readiness, and default deck metadata.
* **Bridge Setup Status**: AnkiConnect, note type, deck, last seen, and actual target deck.
* **Language of Explanations**: Product default is Russian → German.
* **Example Level**: Difficulty setting for generated sentences (A2, B1-B2, C1).

MVP does not include card type toggles or `import_mode`. Bridge polling with claim leases is the only import mode. Backend never pushes to Bridge, and approval alone never creates pending delivery records.

Settings are backed by `GET /settings`, `PATCH /settings`, and recipient CRUD endpoints described in [API.md](./API.md).

## 8. Future Notes (Non-MVP)
* **Quick Capture Mode**: A high-speed entry mode for saving words during a lesson without immediate generation.
* **Mobile Native App**: Dedicated iOS/Android wrappers for better system integration.
* **Advanced Statistics**: Dashboards for tracking session history and vocabulary growth.
* **In-session Quiz**: A feature to test the user on the new words before they are sent to Anki.
* **Classroom UI**: Tools for teachers to manage groups of students and distribute assignments.

## 9. Traceability
* **§4 (Scenario)**: Reflected in the Ideal End-to-End Flow (§4.3).
* **§8.1 (Live Mode)**: Defined in UI Flow (§4.1).
* **§8.2 (Focused Session)**: Defined in UI Flow (§4.2).
* **§10 (Roles)**: Reflected in Owner-centric UI and Recipient delivery tracking.
* **§11 (MVP Scope)**: Governs all Routes and Screen definitions.
* **§18 (Settings)**: Detailed in Settings Screen (§7).
* **§20 (Success Criteria)**: Informs the UX Guardrails (§6).
