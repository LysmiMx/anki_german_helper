import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, User
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus, DeliveryStatus
from backend.services.claim_lease import claim_pending_records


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


async def create_user(db_session) -> User:
    user = User(id=str(uuid.uuid4()), display_name="Maxim")
    db_session.add(user)
    await db_session.commit()
    return user


async def create_card(db_session) -> GeneratedCard:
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
        review_status=CardReviewStatus.APPROVED.value,
        source="source",
        tags=["tag1"],
    )
    db_session.add(card)
    await db_session.commit()
    return card


async def create_delivery_record(
    db_session,
    recipient_user_id: str,
    delivery_status: str = DeliveryStatus.PENDING.value,
    claim_lease_expires_at: datetime | None = None,
    attempt_count: int = 0,
    claimed_by_bridge_id: str | None = None,
) -> DeliveryRecord:
    card = await create_card(db_session)
    record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=card.id,
        recipient_user_id=recipient_user_id,
        delivery_status=delivery_status,
        claimed_by_bridge_id=claimed_by_bridge_id,
        claim_lease_expires_at=claim_lease_expires_at,
        attempt_count=attempt_count,
    )
    db_session.add(record)
    await db_session.commit()
    return record


async def test_expired_lease_can_be_reclaimed(db_session) -> None:
    user = await create_user(db_session)
    record = await create_delivery_record(
        db_session,
        user.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        claim_lease_expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),
        attempt_count=1,
        claimed_by_bridge_id="old-bridge",
    )

    claimed = await claim_pending_records(db_session, user.id, "new-bridge")
    await db_session.refresh(record)

    assert [item["delivery_id"] for item in claimed] == [record.id]
    assert record.delivery_status == DeliveryStatus.IMPORTING.value
    assert record.claimed_by_bridge_id == "new-bridge"
    assert record.claim_lease_expires_at is not None


async def test_non_expired_lease_blocks_claim(db_session) -> None:
    user = await create_user(db_session)
    await create_delivery_record(
        db_session,
        user.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        claim_lease_expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        attempt_count=1,
        claimed_by_bridge_id="old-bridge",
    )

    assert await claim_pending_records(db_session, user.id, "new-bridge") == []


async def test_claim_increments_attempt_count(db_session) -> None:
    user = await create_user(db_session)
    record = await create_delivery_record(db_session, user.id, attempt_count=0)

    await claim_pending_records(db_session, user.id, "bridge-1")
    await db_session.refresh(record)
    assert record.attempt_count == 1

    record.claim_lease_expires_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    await db_session.commit()
    await claim_pending_records(db_session, user.id, "bridge-2")
    await db_session.refresh(record)

    assert record.attempt_count == 2


async def test_claim_stamps_bridge_id(db_session) -> None:
    user = await create_user(db_session)
    record = await create_delivery_record(db_session, user.id)

    await claim_pending_records(db_session, user.id, "test-bridge")
    await db_session.refresh(record)

    assert record.claimed_by_bridge_id == "test-bridge"


async def test_multiple_pending_records_all_claimed(db_session) -> None:
    user = await create_user(db_session)
    records = [await create_delivery_record(db_session, user.id) for _ in range(3)]

    claimed = await claim_pending_records(db_session, user.id, "bridge-1", max_records=10)

    assert {item["delivery_id"] for item in claimed} == {record.id for record in records}
    assert len(claimed) == 3


async def test_claim_respects_max_records_limit(db_session) -> None:
    user = await create_user(db_session)
    for _ in range(5):
        await create_delivery_record(db_session, user.id)

    claimed = await claim_pending_records(db_session, user.id, "bridge-1", max_records=2)

    assert len(claimed) == 2
