from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from backend.domain.statuses import CardReviewStatus, DeliveryStatus, GenerationJobStatus, WordType


def new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Session(TimestampMixin, Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    created_by_user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    input_items: Mapped[list[InputItem]] = relationship(back_populates="session", cascade="all, delete-orphan")
    generated_cards: Mapped[list[GeneratedCard]] = relationship(back_populates="session", cascade="all, delete-orphan")
    generation_jobs: Mapped[list[GenerationJob]] = relationship(back_populates="session", cascade="all, delete-orphan")


class InputItem(Base):
    __tablename__ = "input_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    word: Mapped[str] = mapped_column(String(255), nullable=False)
    context: Mapped[Optional[str]] = mapped_column(Text)
    word_type_override: Mapped[Optional[str]] = mapped_column(String(64), default=WordType.AUTO.value)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session: Mapped[Session] = relationship(back_populates="input_items")
    generated_cards: Mapped[list[GeneratedCard]] = relationship(back_populates="input_item")
    item_errors: Mapped[list[ItemGenerationError]] = relationship(back_populates="input_item")


class GeneratedCard(TimestampMixin, Base):
    __tablename__ = "generated_cards"
    __table_args__ = (
        CheckConstraint(
            "review_status in ('raw', 'generated', 'needs_review', 'approved', 'rejected', 'generation_failed')",
            name="ck_generated_cards_review_status",
        ),
        UniqueConstraint("session_id", "stable_id", name="uq_generated_cards_session_stable_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    input_item_id: Mapped[str] = mapped_column(ForeignKey("input_items.id", ondelete="CASCADE"), nullable=False, index=True)
    stable_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    card_type: Mapped[str] = mapped_column(String(64), nullable=False)
    preposition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    case: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    front: Mapped[str] = mapped_column(Text, nullable=False)
    back: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default=CardReviewStatus.RAW.value)
    source: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    sense_hint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    meaning_hint_ru: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    session: Mapped[Session] = relationship(back_populates="generated_cards")
    input_item: Mapped[InputItem] = relationship(back_populates="generated_cards")
    delivery_records: Mapped[list[DeliveryRecord]] = relationship(back_populates="card", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    default_deck: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    delivery_records: Mapped[list[DeliveryRecord]] = relationship(back_populates="recipient_user", cascade="all, delete-orphan")
    bridges: Mapped[list[Bridge]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Bridge(Base):
    __tablename__ = "bridges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    bridge_id: Mapped[Optional[str]] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped[User] = relationship(back_populates="bridges")
    bridge_tokens: Mapped[list[BridgeToken]] = relationship(
        primaryjoin="and_(Bridge.user_id == foreign(BridgeToken.user_id), Bridge.bridge_id == foreign(BridgeToken.bridge_id))",
        back_populates="bridge",
        viewonly=True,
    )


class DeliveryRecord(TimestampMixin, Base):
    __tablename__ = "delivery_records"
    __table_args__ = (
        UniqueConstraint("card_id", "recipient_user_id", name="uq_delivery_card_user"),
        CheckConstraint(
            "delivery_status in ('pending', 'importing', 'imported', 'failed', 'duplicate_skipped')",
            name="ck_delivery_records_delivery_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    card_id: Mapped[str] = mapped_column(ForeignKey("generated_cards.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default=DeliveryStatus.PENDING.value)
    target_bridge_id: Mapped[Optional[str]] = mapped_column(ForeignKey("bridges.id"), nullable=True)
    claimed_by_bridge_id: Mapped[Optional[str]] = mapped_column(String(255))
    claim_lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    card: Mapped[GeneratedCard] = relationship(back_populates="delivery_records")
    recipient_user: Mapped[User] = relationship(back_populates="delivery_records")


class BridgeToken(Base):
    __tablename__ = "bridge_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    bridge_id: Mapped[Optional[str]] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    bridge: Mapped[Optional[Bridge]] = relationship(
        primaryjoin="and_(foreign(BridgeToken.user_id) == Bridge.user_id, foreign(BridgeToken.bridge_id) == Bridge.bridge_id)",
        back_populates="bridge_tokens",
        uselist=False,
        viewonly=True,
    )


class GenerationJob(TimestampMixin, Base):
    __tablename__ = "generation_jobs"
    __table_args__ = (
        CheckConstraint(
            "status in ('queued', 'processing', 'completed', 'completed_with_errors', 'failed')",
            name="ck_generation_jobs_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=GenerationJobStatus.QUEUED.value)
    total_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    session: Mapped[Session] = relationship(back_populates="generation_jobs")
    item_errors: Mapped[list[ItemGenerationError]] = relationship(back_populates="job", cascade="all, delete-orphan")


class ItemGenerationError(Base):
    __tablename__ = "item_generation_errors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    input_item_id: Mapped[str] = mapped_column(ForeignKey("input_items.id", ondelete="CASCADE"), nullable=False, index=True)
    error_type: Mapped[str] = mapped_column(String(128), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_llm_output: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    job: Mapped[GenerationJob] = relationship(back_populates="item_errors")
    input_item: Mapped[InputItem] = relationship(back_populates="item_errors")


class Settings(TimestampMixin, Base):
    __tablename__ = "settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, unique=True, index=True)
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    default_deck: Mapped[Optional[str]] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="ru")
    difficulty_level: Mapped[str] = mapped_column(String(16), nullable=False, default="B1")
