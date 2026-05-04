import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus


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
async def sample_card(db_session):
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id="owner-1")
    db_session.add(session)
    await db_session.flush()
    item = InputItem(id=str(uuid.uuid4()), session_id=session.id, word="warten")
    db_session.add(item)
    await db_session.flush()
    card = GeneratedCard(
        id=str(uuid.uuid4()),
        session_id=session.id,
        input_item_id=item.id,
        stable_id="de_verb_rektion_warten_auf_akk",
        card_type="verb_rektion",
        front="warten ___ + welcher Kasus?",
        back="warten auf + Akkusativ",
        review_status=CardReviewStatus.NEEDS_REVIEW.value,
    )
    db_session.add(card)
    await db_session.commit()
    return card


@pytest.mark.asyncio
async def test_edit_card_persists(db_session, sample_card) -> None:
    sample_card.front = "EDITED FRONT"
    sample_card.back = "EDITED BACK"
    await db_session.commit()
    await db_session.refresh(sample_card)
    assert sample_card.front == "EDITED FRONT"
    assert sample_card.back == "EDITED BACK"


@pytest.mark.asyncio
async def test_approve_does_not_create_delivery_record(db_session, sample_card) -> None:
    sample_card.review_status = CardReviewStatus.APPROVED.value
    await db_session.commit()
    await db_session.refresh(sample_card)
    assert sample_card.review_status == CardReviewStatus.APPROVED.value

    records = (
        await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == sample_card.id))
    ).scalars().all()
    assert len(records) == 0


@pytest.mark.asyncio
async def test_rejected_card_status(db_session, sample_card) -> None:
    sample_card.review_status = CardReviewStatus.REJECTED.value
    await db_session.commit()
    await db_session.refresh(sample_card)
    assert sample_card.review_status == CardReviewStatus.REJECTED.value
