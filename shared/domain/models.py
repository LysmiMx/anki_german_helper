from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DomainModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Session(DomainModel):
    id: UUID
    created_by_user_id: UUID
    status: str
    created_at: datetime
    updated_at: datetime


class InputItem(DomainModel):
    id: UUID
    session_id: UUID
    word: str
    context: Optional[str] = None
    word_type_override: Optional[str] = None
    created_at: datetime


class GeneratedCard(DomainModel):
    id: UUID
    session_id: UUID
    input_item_id: UUID
    stable_id: str
    card_type: str
    front: str
    back: str
    review_status: str
    source: Optional[str] = None
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class User(DomainModel):
    id: UUID
    display_name: str
    is_active: bool
    default_deck: Optional[str] = None
    created_at: datetime


class DeliveryRecord(DomainModel):
    id: UUID
    card_id: UUID
    recipient_user_id: UUID
    target_bridge_id: Optional[UUID] = None
    delivery_status: str
    claimed_by_bridge_id: Optional[str] = None
    claim_lease_expires_at: Optional[datetime] = None
    attempt_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BridgeToken(DomainModel):
    id: UUID
    user_id: UUID
    token_hash: str
    bridge_id: Optional[str] = None
    is_active: bool
    created_at: datetime


class Bridge(DomainModel):
    id: UUID
    user_id: UUID
    bridge_id: Optional[str] = None
    is_active: bool
    created_at: datetime


class GenerationJob(DomainModel):
    id: UUID
    session_id: UUID
    status: str
    total_items: int
    processed_items: int
    error_count: int
    created_at: datetime
    updated_at: datetime


class ItemError(DomainModel):
    id: UUID
    job_id: UUID
    input_item_id: UUID
    error_type: str
    error_message: str
    raw_llm_output: Optional[str] = None
    created_at: datetime


class Settings(DomainModel):
    id: UUID
    user_id: UUID
    username: str
    default_deck: Optional[str] = None
    language: str
    difficulty_level: str
    created_at: datetime
    updated_at: datetime
