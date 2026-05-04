import uuid

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, Session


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


@pytest.mark.asyncio
async def test_all_tables_created(engine) -> None:
    async with engine.connect() as conn:
        table_names = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
    expected = {
        "sessions",
        "input_items",
        "generated_cards",
        "users",
        "delivery_records",
        "bridge_tokens",
        "generation_jobs",
        "item_generation_errors",
        "settings",
    }
    assert expected.issubset(set(table_names))


@pytest.mark.asyncio
async def test_card_without_delivery_record(db_session) -> None:
    session = Session(id=str(uuid.uuid4()), created_by_user_id=str(uuid.uuid4()))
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
        review_status="needs_review",
    )
    db_session.add(card)
    await db_session.commit()

    result = await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card.id))
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_enum_check_constraints_exist(engine) -> None:
    async with engine.connect() as conn:
        generated_card_sql = await conn.scalar(
            text("select sql from sqlite_master where type = 'table' and name = 'generated_cards'")
        )
        delivery_record_sql = await conn.scalar(
            text("select sql from sqlite_master where type = 'table' and name = 'delivery_records'")
        )
        generation_job_sql = await conn.scalar(
            text("select sql from sqlite_master where type = 'table' and name = 'generation_jobs'")
        )

    assert "ck_generated_cards_review_status" in generated_card_sql
    assert "ck_delivery_records_delivery_status" in delivery_record_sql
    assert "ck_generation_jobs_status" in generation_job_sql
