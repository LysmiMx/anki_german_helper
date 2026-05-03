from enum import Enum


class CardReviewStatus(str, Enum):
    RAW = "raw"
    GENERATED = "generated"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    GENERATION_FAILED = "generation_failed"


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    IMPORTING = "importing"
    IMPORTED = "imported"
    FAILED = "failed"
    DUPLICATE_SKIPPED = "duplicate_skipped"


class GenerationJobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"


class BridgeReadinessStatus(str, Enum):
    NEVER_SEEN = "never_seen"
    ONLINE = "online"
    OFFLINE = "offline"


class AnkiConnectStatus(str, Enum):
    REACHABLE = "reachable"
    UNREACHABLE = "unreachable"


class NoteTypeStatus(str, Enum):
    EXISTS = "exists"
    MISSING = "missing"
    CREATED = "created"


class DeckStatus(str, Enum):
    EXISTS = "exists"
    MISSING = "missing"


class WordType(str, Enum):
    AUTO = "auto"
    VERB_WITH_GOVERNMENT = "verb_with_government"
    NOUN = "noun"
    ADJECTIVE_WITH_GOVERNMENT = "adjective_with_government"


class CardType(str, Enum):
    VERB_REKTION = "verb_rektion"
    VERB_PRODUCTION = "verb_production"
    VERB_WO_QUESTION = "verb_wo_question"
    VERB_DA_WORD = "verb_da_word"
    NOUN_ARTICLE_PLURAL = "noun_article_plural"
    NOUN_COLLOCATION = "noun_collocation"
    ADJ_REKTION = "adj_rektion"
    ADJ_PRODUCTION = "adj_production"
