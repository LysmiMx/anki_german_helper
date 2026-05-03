import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, Recipient
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus, DeliveryStatus
from backend.routes.cards import BulkApproveRequest, CardUpdateRequest, approve_selected_cards, update_card
from backend.routes.send import SendRequest, send_cards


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


async def create_session(db_session) -> SessionModel:
    session = SessionModel(id=str(uuid.uuid4()), owner_id="owner-1")
    db_session.add(session)
    await db_session.commit()
    return session


async def create_card(db_session, session_id: str, review_status: str = CardReviewStatus.NEEDS_REVIEW.value) -> GeneratedCard:
    item = InputItem(id=str(uuid.uuid4()), session_id=session_id, word="warten")
    db_session.add(item)
    await db_session.flush()
    card = GeneratedCard(
        id=str(uuid.uuid4()),
        session_id=session_id,
        input_item_id=item.id,
        stable_id=f"de_verb_rektion_warten_auf_akk_{uuid.uuid4()}",
        card_type="verb_rektion",
        front="warten ___ + welcher Kasus?",
        back="warten auf + Akkusativ",
        review_status=review_status,
        source="source",
        tags=["tag1"],
    )
    db_session.add(card)
    await db_session.commit()
    return card


async def create_recipient(db_session) -> Recipient:
    recipient = Recipient(id=str(uuid.uuid4()), display_name="Owner")
    db_session.add(recipient)
    await db_session.commit()
    return recipient


async def delivery_records(db_session, card_id: str | None = None) -> list[DeliveryRecord]:
    stmt = select(DeliveryRecord)
    if card_id is not None:
        stmt = stmt.where(DeliveryRecord.card_id == card_id)
    return (await db_session.execute(stmt)).scalars().all()


async def test_approve_does_not_create_delivery_record(db_session) -> None:
    session = await create_session(db_session)
    card = await create_card(db_session, session.id)

    result = await update_card(card.id, CardUpdateRequest(action="approve"), db=db_session)

    assert result["review_status"] == CardReviewStatus.APPROVED.value
    assert await delivery_records(db_session, card.id) == []


async def test_bulk_approve_does_not_create_delivery_records(db_session) -> None:
    session = await create_session(db_session)
    cards = [await create_card(db_session, session.id) for _ in range(3)]
    card_ids = [c.id for c in cards]

    result = await approve_selected_cards(session.id, BulkApproveRequest(card_ids=card_ids), db=db_session)

    assert result == {"approved_count": 3}
    assert await delivery_records(db_session) == []


async def test_reject_does_not_create_delivery_record(db_session) -> None:
    session = await create_session(db_session)
    card = await create_card(db_session, session.id)

    result = await update_card(card.id, CardUpdateRequest(action="reject"), db=db_session)

    assert result["review_status"] == CardReviewStatus.REJECTED.value
    assert await delivery_records(db_session, card.id) == []


async def test_send_without_approve_returns_409(db_session) -> None:
    session = await create_session(db_session)
    card = await create_card(db_session, session.id)
    recipient = await create_recipient(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await send_cards(session.id, SendRequest(card_ids=[card.id], recipient_ids=[recipient.id]), db=db_session)

    assert exc_info.value.status_code == 409
    assert await delivery_records(db_session, card.id) == []


async def test_send_after_approve_creates_record(db_session) -> None:
    session = await create_session(db_session)
    card = await create_card(db_session, session.id)
    recipient = await create_recipient(db_session)

    await update_card(card.id, CardUpdateRequest(action="approve"), db=db_session)
    result = await send_cards(session.id, SendRequest(card_ids=[card.id], recipient_ids=[recipient.id]), db=db_session)
    records = await delivery_records(db_session, card.id)

    assert result == {"created_delivery_records": 1}
    assert len(records) == 1
    assert records[0].delivery_status == DeliveryStatus.PENDING.value


async def test_approve_then_send_then_approve_again_no_duplicate_records(db_session) -> None:
    session = await create_session(db_session)
    card = await create_card(db_session, session.id)
    recipient = await create_recipient(db_session)

    await update_card(card.id, CardUpdateRequest(action="approve"), db=db_session)
    await send_cards(session.id, SendRequest(card_ids=[card.id], recipient_ids=[recipient.id]), db=db_session)
    with pytest.raises(HTTPException) as exc_info:
        await update_card(card.id, CardUpdateRequest(action="approve"), db=db_session)

    assert exc_info.value.status_code == 409
    assert len(await delivery_records(db_session, card.id)) == 1
