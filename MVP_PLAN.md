# MVP Implementation Plan

## 1. Purpose
MVP_PLAN.md defines the implementation order, milestones, acceptance criteria, risks, and deferred scope for the German Anki Helper MVP.

This is a planning document. `requirements.md`, `SPEC.md`, `API.md`, `CARD_TYPES.md`, and `FRONTEND.md` are authoritative for business rules, architecture, contracts, card schemas, and UI behavior.

## 2. MVP Success Criteria
The MVP is successful when the owner can:
1. Open the app from a laptop or phone
2. Add 10–20 German words during a study session
3. Receive generated cards
4. Quickly review and fix mistakes
5. Approve cards, then explicitly Send them
6. See that the cards appeared in Anki
7. Avoid manually sending .csv or .apkg files
8. Repeat the process in the next session without complex setup

## 3. Guiding Principle
> A card should appear quickly, be grammatically useful, and get into both participants' Anki without unnecessary manual work.

Build the thinnest possible end-to-end slice first (one word → one card → Owner's local Anki), then add backend queueing, then add one study partner. Multi-recipient delivery is not the first implementation slice.

## 4. MVP Stages

### MVP-0: Single User, Local Import to Owner's Anki
**Goal**: Prove one word can become one reviewed card in the Owner's local Anki without multi-recipient delivery.
**Scope**:
- Session and InputItem models.
- Structured LLM output without `stable_id`; backend validation and backend-computed StableID.
- Review/edit/approve/reject for the Owner.
- Local Bridge setup: token config, AnkiConnect check, note type check/create, deck check, readiness output.
- Local import to Owner's Anki through Bridge + AnkiConnect.

**Done Criteria**:
- [ ] One Owner can generate, review, approve, and locally import one card.
- [ ] Approval alone never imports or creates backend delivery records.
- [ ] Bridge reports AnkiConnect, note type, deck, and actual target deck readiness.
- [ ] Backend never writes directly to AnkiWeb.

### MVP-1: Backend Queue + Owner Bridge
**Goal**: Add explicit Send and a persistent backend queue for the Owner recipient.
**Scope**:
- `POST /sessions/{session_id}/send` creates Owner delivery records for approved cards only.
- `GET /sessions/{session_id}/delivery` supports the delivery screen.
- Bridge claim/lease endpoint changes records from `pending` to `importing` atomically.
- Bridge reports `imported`, `failed`, or `duplicate_skipped`.
- Manual retry changes `failed` back to `pending`.

**Done Criteria**:
- [ ] Send is the only operation that creates delivery records.
- [ ] Claims use leases to avoid duplicate imports and recover from crashed Bridge workers.
- [ ] Owner delivery status is visible at session level.

### MVP-2: Second Recipient Delivery
**Goal**: Add one study partner recipient with independent Bridge readiness and delivery status.
**Scope**:
- Second recipient record with Bridge token and readiness fields.
- Send can create records for Owner, study partner, or both.
- Each Bridge claims only records for the recipient bound to its token.
- UI shows each recipient's readiness, actual target deck, and per-card delivery status.

**Done Criteria**:
- [ ] One study partner can receive the same sent cards through their own Bridge.
- [ ] Owner and study partner statuses are independent.
- [ ] The product remains scoped to personal use with one study partner.

## 5. Implementation Milestones

### Milestone 1: Foundation — Domain Schema and Data Model
**Goal**: Define the core data structures that all other milestones depend on.
**Scope**:
- Session model (id, owner_id, status, created_at)
- InputItem model (id, session_id, word, context, word_type_override)
- Card model (card_id, session_id, input_item_id, stable_id, front, back, review_status, word_type, card_type)
- Recipient model (recipient_id, name, active, default_deck_metadata, readiness fields, actual_target_deck)
- Delivery record model (delivery_id, card_id, recipient_id, status, claim lease fields, updated_at)
- CardReviewStatus enum: raw, generated, needs_review, approved, rejected, generation_failed
- DeliveryStatus enum: pending, importing, imported, failed, duplicate_skipped
- Stable ID generation logic: backend-computed grammar IDs for rection/article cards and content-hash suffixes for production/collocation cards
- Custom Anki note type: `GermanAnkiHelperBasic` with `StableID`, `Front`, `Back`, `Source`, `Tags`

**Done Criteria**:
- [ ] All models defined with field types and constraints
- [ ] Status enums documented
- [ ] Stable ID format specified with examples for all 8 card types in `CARD_TYPES.md`
- [ ] Stable ID format prevents distinct production/collocation cards from collapsing into duplicates
- [ ] No application code — schema/contract documentation only

### Milestone 2: Card Generation — LLM Integration
**Goal**: Generate grammatically-focused cards from a word input using LLM.
**Scope**:
- CardGenerationService contract (provider-agnostic interface)
- One configured LLM provider for MVP
- Input: `items[]` where each item has word, context, and word_type override → output: structured card data without `stable_id`
- Backend validates LLM output and computes `stable_id`
- Backend normalizes/validates any LLM-proposed slug before using it in StableID computation
- Generation job lifecycle: queued → processing → completed/completed_with_errors/failed
- Error handling: malformed item output creates item/card-level error; valid items still enter review
- Card types generated per word type:
  - verb_with_government → Verb Rektion, Verb Production, Wo-Question, Da-Word
  - noun → Noun Article+Plural, Noun Collocation
  - adjective_with_government → Adjective Rektion, Adjective Production

**Done Criteria**:
- [ ] CardGenerationService interface defined
- [ ] All 8 card types can be generated for appropriate word types
- [ ] Malformed item output handled gracefully without failing the whole batch when other items are valid
- [ ] Generated cards enter needs_review status automatically
- [ ] LLM output schema excludes stable_id

### Milestone 3: Review Workflow — Owner Approval
**Goal**: Owner can review, edit, approve, and reject generated cards before any delivery.
**Scope**:
- Review queue: list cards in needs_review status
- Approve single card → status: approved
- Reject single card → status: rejected (terminal, no delivery)
- Edit card (front/back) before approval
- Bulk approve: approve all needs_review cards at once
- Approval does not create delivery records

**Done Criteria**:
- [ ] Owner can see all needs_review cards
- [ ] Approve/reject/edit actions work per card
- [ ] Bulk approve works
- [ ] No card reaches delivery queue without explicit approval and explicit Send
- [ ] Rejected cards never enter delivery queue

### Milestone 4: Backend Delivery Queue
**Goal**: Send creates persistent per-recipient pending delivery records on the backend.
**Scope**:
- POST /sessions/{session_id}/send: owner selects recipients and creates delivery record per approved card per recipient with status = pending
- Send rejects non-approved `card_ids` with no partial delivery-record creation
- Delivery records persist across restarts (no in-memory-only queue)
- Claim/lease semantics prevent duplicate imports and recover from Bridge crashes
- Session status API: GET /sessions/{session_id}/delivery for the delivery screen; per-card status remains optional for detail views
- Retry endpoint: POST /cards/{card_id}/retry for failed deliveries
- Retry is manual: failed → Retry → pending; no infinite automatic retry loop
- Partial failure: one recipient failing does not affect others

**Done Criteria**:
- [ ] Send creates N delivery records (one per selected recipient)
- [ ] Delivery records survive backend restart
- [ ] Pending records become importing only through claim/lease
- [ ] Per-recipient status is queryable
- [ ] Retry re-queues failed delivery to pending

### Milestone 5: Local Anki Bridge — First Recipient Import
**Goal**: The first recipient's local Bridge claims backend records and imports sent cards into local Anki via AnkiConnect.
**Scope**:
- Bridge reports readiness, then claims pending records through the claim/lease endpoint; recipient is derived from Bridge token
- Bridge checks `StableID` in custom note type `GermanAnkiHelperBasic` before import
- Bridge calls AnkiConnect addNote for each pending card using fields StableID, Front, Back, Source, Tags
- Bridge reports outcome: POST /bridge/results with imported/failed/duplicate_skipped per card
- Error cases: AnkiConnect unavailable → failed; deck missing → failed with "deck not found"; backend/local deck conflict → deck_mismatch; duplicate → duplicate_skipped
- Bridge authenticates with recipient-bound Bearer token distinct from owner token
- Bridge local `target_deck` controls where cards are written; backend deck is metadata/default

**Done Criteria**:
- [ ] Owner's Bridge successfully imports an approved card into Anki Desktop
- [ ] Duplicate detection works (StableID field check before import)
- [ ] Failed import preserved in queue for retry
- [ ] Duplicate existing note is skipped, not updated automatically
- [ ] Bridge reports status back to backend correctly
- [ ] AnkiConnect never exposed to public internet

### Milestone 6: Second Recipient Delivery
**Goal**: A second recipient's local Bridge independently polls and imports the same approved cards.
**Scope**:
- Second recipient configured in settings
- Send creates delivery records for both owner and second recipient
- Second recipient's Bridge polls independently with their own token
- Per-recipient status shown in frontend delivery screen
- Owner sees both recipients' statuses

**Done Criteria**:
- [ ] Second recipient receives same approved cards in their Anki
- [ ] Owner and recipient statuses are independent (one can be imported while other is pending)
- [ ] Frontend shows per-recipient status for all cards

### Milestone 7: Frontend Integration
**Goal**: Web frontend connects all milestones into a usable session flow.
**Scope**:
- Home screen with Live Mode / Focused Session Mode selection
- Word input screen (single and bulk)
- Generation progress screen
- Review queue screen with approve/edit/reject
- Delivery status screen with per-recipient badges
- Settings screen (username, default deck metadata, recipients, Bridge setup/readiness, language, example level)
- Responsive for laptop and phone browser

**Done Criteria**:
- [ ] Full flow works end-to-end in browser: create session → add items → generate → review/edit/reject → approve → select recipients → Send → delivery status
- [ ] Both Live Mode and Focused Session Mode flows work
- [ ] Delivery status updates visible without page refresh (polling or SSE)
- [ ] Settings persist across sessions

### Milestone 8: Documentation and QA
**Goal**: Documentation set complete and QA scenarios pass.
**Scope**:
- requirements.md, SPEC.md, CARD_TYPES.md, API.md, FRONTEND.md, MVP_PLAN.md complete
- All QA evidence files present in .sisyphus/evidence/
- No unresolved placeholder markers in any doc
- Forbidden scope absent from MVP docs

**Done Criteria**:
- [ ] All 6 docs exist and pass QA scenarios
- [ ] Evidence files present for all tasks
- [ ] No forbidden scope in MVP sections

## 5. Critical Path
```
M1 (Schema) → M2 (Generation) → M3 (Review) → M4 (Queue) → M5 (Bridge/Owner) → M6 (Second Recipient) → M7 (Frontend) → M8 (Docs QA)
```
M1-M4 can be developed backend-first. M5 requires Anki Desktop + AnkiConnect available for testing. M7 can be developed in parallel with M4-M6 using mock API.

## 6. Deferred Features / Out of Scope
Explicitly excluded from MVP:
- Classroom system, teacher and student roles, organizations
- Public platform, card marketplace
- Direct import into AnkiWeb without local client — no public AnkiWeb write API exists
- Storing AnkiWeb passwords — security prohibition
- Mobile native app
- Automatic Duden/Wiktionary dictionary parsing
- Advanced learning statistics
- Full SRS inside the product
- Syncing review progress between users
- Quick Capture Mode for school lessons
- .apkg export for manual sharing — fallback only, not critical path
- In-session quiz before Anki import
- Automatic dictionary verification against multiple sources
- Support for more than 2 users — architecture supports it, not MVP priority
- Session history
- Personal card type settings per user
- MVP `import_mode` setting; Bridge polling/claiming is fixed for MVP
- Automatic CEFR level detection
- Card generation from text / PDFs

## 7. Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| LLM errors in government/articles/cases | Wrong cards imported | Mandatory review before import; quick edit in review queue |
| AnkiConnect unavailable (Anki not running) | Delivery fails | Persistent delivery record; user can manually retry failed imports |
| Product scope creep into platform | MVP never ships | Strict MVP boundary; every feature evaluated against "does this help create cards faster?" |
| Overly complex cards | Users stop reviewing | One focus per card; simple B1-B2 examples; active production priority |
| Bridge setup friction | Recipients don't install Bridge | Clear setup docs; minimal config (token + deck name) |

## 8. Traceability
- §11 (MVP Scope) → Milestones 1-7
- §12 (Out of Scope) → Deferred Features §6
- §13 (Non-MVP Features) → Deferred Features §6
- §20 (MVP Success Criteria) → §2 above
- §21 (Main Risks) → Risks §7
- §22 (MVP Summary) → Guiding Principle §3
