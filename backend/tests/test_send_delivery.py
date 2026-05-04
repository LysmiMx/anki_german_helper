import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, User
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus, DeliveryStatus
from backend.routes.bridge_routes import ResultReport, report_result
from backend.routes.retry import retry_delivery
from backend.services.claim_lease import claim_pending_records
from backend.services.send_service import SendService


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def db_session(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest.fixture
async def maxim_user(db_session):
    user = User(id=str(uuid.uuid4()), display_name="Maxim")
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.fixture
async def sample_card(db_session):
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="user-1")
    db_session.add(session)
    await db_session.flush()
    item = InputItem(id=str(uuid.uuid4()), session_id=session.id, word="warten")
    db_session.add(item)
    await db_session.flush()
    card = GeneratedCard(
        id=str(uuid.uuid4()),
        session_id=session.id,
        input_item_id=item.id,
        stable_id=f"de_verb_rektion_warten_auf_akk_{uuid.uuid4()}",
        card_type="verb_rektion",
        front="warten ___ + welcher Kasus?",
        back="warten auf + Akkusativ",
        review_status=CardReviewStatus.NEEDS_REVIEW.value,
        source="source",
        tags=["tag1"],
    )
    db_session.add(card)
    await db_session.commit()
    return card


async def delivery_records(db_session, card_id: str) -> list[DeliveryRecord]:
    return (
        await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card_id))
    ).scalars().all()


@pytest.mark.asyncio
async def test_send_approved_card_creates_delivery_record(db_session, sample_card, maxim_user) -> None:
    sample_card.review_status = CardReviewStatus.APPROVED.value
    await db_session.commit()

    result = await SendService(db_session).send_cards([sample_card.id], [maxim_user.id])
    records = await delivery_records(db_session, sample_card.id)

    assert result == {"created_delivery_records": 1}
    assert len(records) == 1
    assert records[0].delivery_status == DeliveryStatus.PENDING.value
    assert records[0].recipient_user_id == maxim_user.id


@pytest.mark.asyncio
async def test_send_unapproved_card_raises_value_error(db_session, sample_card, maxim_user) -> None:
    with pytest.raises(ValueError):
        await SendService(db_session).send_cards([sample_card.id], [maxim_user.id])

    assert await delivery_records(db_session, sample_card.id) == []


@pytest.mark.asyncio
async def test_send_idempotent(db_session, sample_card, maxim_user) -> None:
    sample_card.review_status = CardReviewStatus.APPROVED.value
    await db_session.commit()

    first = await SendService(db_session).send_cards([sample_card.id], [maxim_user.id])
    second = await SendService(db_session).send_cards([sample_card.id], [maxim_user.id])
    records = await delivery_records(db_session, sample_card.id)

    assert first == {"created_delivery_records": 1}
    assert second == {"created_delivery_records": 0}
    assert len(records) == 1


@pytest.mark.asyncio
async def test_claim_returns_pending_records(db_session, sample_card, maxim_user) -> None:
    sample_card.review_status = CardReviewStatus.APPROVED.value
    record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=sample_card.id,
        recipient_user_id=maxim_user.id,
        delivery_status=DeliveryStatus.PENDING.value,
        attempt_count=0,
    )
    db_session.add(record)
    await db_session.commit()

    claimed = await claim_pending_records(db_session, maxim_user.id, "bridge-1")
    await db_session.refresh(record)

    assert len(claimed) == 1
    assert claimed[0]["delivery_id"] == record.id
    assert record.delivery_status == DeliveryStatus.IMPORTING.value
    assert record.claimed_by_bridge_id == "bridge-1"
    assert record.attempt_count == 1


@pytest.mark.asyncio
async def test_claim_does_not_return_non_expired_importing(db_session, sample_card, maxim_user) -> None:
    record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=sample_card.id,
        recipient_user_id=maxim_user.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        claimed_by_bridge_id="bridge-1",
        claim_lease_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        attempt_count=1,
    )
    db_session.add(record)
    await db_session.commit()

    assert await claim_pending_records(db_session, maxim_user.id, "bridge-2") == []


@pytest.mark.asyncio
async def test_result_imported_updates_status(db_session, sample_card, maxim_user) -> None:
    sample_card.review_status = CardReviewStatus.APPROVED.value
    record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=sample_card.id,
        recipient_user_id=maxim_user.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        attempt_count=1,
    )
    db_session.add(record)
    await db_session.commit()

    result = await report_result(
        ResultReport(delivery_id=record.id, outcome="imported", stable_id=sample_card.stable_id),
        principal={"user_id": maxim_user.id, "bridge_id": "bridge-1"},
        db=db_session,
    )
    await db_session.refresh(record)
    await db_session.refresh(sample_card)

    assert result["status"] == DeliveryStatus.IMPORTED.value
    assert record.delivery_status == DeliveryStatus.IMPORTED.value
    assert sample_card.review_status == CardReviewStatus.APPROVED.value


@pytest.mark.asyncio
async def test_retry_failed_to_pending(db_session, sample_card, maxim_user) -> None:
    record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=sample_card.id,
        recipient_user_id=maxim_user.id,
        delivery_status=DeliveryStatus.FAILED.value,
        attempt_count=1,
        error_message="boom",
    )
    db_session.add(record)
    await db_session.commit()

    result = await retry_delivery(sample_card.id, db=db_session)
    await db_session.refresh(record)

    assert result == {"retried": 1}
    assert record.delivery_status == DeliveryStatus.PENDING.value
    assert record.error_message is None
