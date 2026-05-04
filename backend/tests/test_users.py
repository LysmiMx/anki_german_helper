import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.db.database import get_db
from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, User
from backend.domain.models import Session as SessionModel
from backend.domain.statuses import CardReviewStatus, DeliveryStatus
from backend.main import app
from backend.routes.bridge_routes import ResultReport, report_result
from backend.services.bridge_token_service import BridgeTokenService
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
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()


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


async def create_user(db_session, display_name: str) -> User:
    user = User(id=str(uuid.uuid4()), display_name=display_name)
    db_session.add(user)
    await db_session.commit()
    return user


async def test_create_maxim_user(client) -> None:
    response = await client.post(
        "/api/v1/users",
        json={"display_name": "Maxim", "default_deck": "Deutsch::Maxim"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"]
    assert data["display_name"] == "Maxim"
    assert data["default_deck"] == "Deutsch::Maxim"
    assert data["is_active"] is True


async def test_list_users_includes_maxim_and_alex(client, db_session) -> None:
    first = await create_user(db_session, "Maxim")
    second = await create_user(db_session, "Alex")

    response = await client.get("/api/v1/users")

    assert response.status_code == 200
    users = response.json()["users"]
    ids = {user["id"] for user in users}
    assert {first.id, second.id}.issubset(ids)


async def test_update_user_display_name_to_alex(client, db_session) -> None:
    user = await create_user(db_session, "Maxim")

    response = await client.patch(f"/api/v1/users/{user.id}", json={"display_name": "Alex"})

    assert response.status_code == 200
    assert response.json()["display_name"] == "Alex"
    await db_session.refresh(user)
    assert user.display_name == "Alex"


async def test_deactivate_user(client, db_session) -> None:
    user = await create_user(db_session, "Alex")

    response = await client.delete(f"/api/v1/users/{user.id}")

    await db_session.refresh(user)

    assert response.status_code == 204
    assert user.is_active is False


async def test_create_bridge_token_for_alex_user(client, db_session) -> None:
    user = await create_user(db_session, "Alex")

    response = await client.post(f"/api/v1/users/{user.id}/tokens", json={"bridge_id": "alex-bridge"})

    assert response.status_code == 201
    data = response.json()
    assert data["user_id"] == user.id
    assert data["bridge_id"] == "alex-bridge"
    assert data["token"]
    assert data["is_active"] is True


async def test_list_bridge_tokens_excludes_plaintext_token(client, db_session) -> None:
    user = await create_user(db_session, "Alex")
    created = await BridgeTokenService(db_session).create_token(user.id, "alex-bridge")

    response = await client.get(f"/api/v1/users/{user.id}/tokens")

    assert response.status_code == 200
    tokens = response.json()["tokens"]
    assert tokens == [{"id": created["id"], "bridge_id": "alex-bridge", "is_active": True}]
    assert "token" not in tokens[0]


async def test_alex_token_cannot_claim_maxim_records(client, db_session) -> None:
    maxim = await create_user(db_session, "Maxim")
    alex = await create_user(db_session, "Alex")
    card = await create_card(db_session)
    db_session.add(
        DeliveryRecord(
            id=str(uuid.uuid4()),
            card_id=card.id,
            recipient_user_id=maxim.id,
            delivery_status=DeliveryStatus.PENDING.value,
            attempt_count=0,
        )
    )
    token = await BridgeTokenService(db_session).create_token(alex.id, "alex-bridge")

    response = await client.post(
        "/api/v1/bridge/claims",
        headers={"Authorization": f"Bearer {token['token']}"},
        json={"bridge_id": "alex-bridge", "max_records": 10},
    )

    assert response.status_code == 200
    assert response.json() == {"records": []}
    assert await claim_pending_records(db_session, alex.id, "alex-bridge") == []


async def test_send_to_maxim_and_alex_creates_two_records(db_session) -> None:
    maxim = await create_user(db_session, "Maxim")
    alex = await create_user(db_session, "Alex")
    card = await create_card(db_session)

    result = await SendService(db_session).send_cards([card.id], [maxim.id, alex.id])
    records = (
        await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card.id))
    ).scalars().all()

    assert result == {"created_delivery_records": 2}
    assert len(records) == 2
    assert {record.recipient_user_id for record in records} == {maxim.id, alex.id}
    assert {record.delivery_status for record in records} == {DeliveryStatus.PENDING.value}


async def test_maxim_imported_alex_still_pending(db_session) -> None:
    maxim = await create_user(db_session, "Maxim")
    alex = await create_user(db_session, "Alex")
    card = await create_card(db_session)
    maxim_record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=card.id,
        recipient_user_id=maxim.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        attempt_count=1,
    )
    alex_record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=card.id,
        recipient_user_id=alex.id,
        delivery_status=DeliveryStatus.PENDING.value,
        attempt_count=0,
    )
    db_session.add_all([maxim_record, alex_record])
    await db_session.commit()

    await report_result(
        ResultReport(delivery_id=maxim_record.id, outcome="imported", stable_id=card.stable_id),
        principal={"user_id": maxim.id, "bridge_id": "maxim-bridge"},
        db=db_session,
    )
    await db_session.refresh(maxim_record)
    await db_session.refresh(alex_record)

    assert maxim_record.delivery_status == DeliveryStatus.IMPORTED.value
    assert alex_record.delivery_status == DeliveryStatus.PENDING.value


@pytest.mark.asyncio
async def test_alex_offline_catchup(db_session) -> None:
    """Alex bridge offline: Maxim imports, Alex records stay pending. Then Alex imports."""
    maxim = await create_user(db_session, "Maxim")
    alex = await create_user(db_session, "Alex")
    card = await create_card(db_session)

    await BridgeTokenService(db_session).create_token(maxim.id, "maxim-bridge")
    await BridgeTokenService(db_session).create_token(alex.id, "alex-bridge")
    await SendService(db_session).send_cards([card.id], [maxim.id, alex.id])

    maxim_claimed = await claim_pending_records(db_session, maxim.id, "maxim-bridge")
    assert len(maxim_claimed) == 1
    await report_result(
        ResultReport(delivery_id=maxim_claimed[0]["delivery_id"], outcome="imported", stable_id=card.stable_id),
        principal={"user_id": maxim.id, "bridge_id": "maxim-bridge"},
        db=db_session,
    )

    alex_records = (
        await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.recipient_user_id == alex.id))
    ).scalars().all()
    assert len(alex_records) == 1
    assert all(record.delivery_status == DeliveryStatus.PENDING.value for record in alex_records)

    alex_claimed = await claim_pending_records(db_session, alex.id, "alex-bridge")
    assert len(alex_claimed) == 1

    await report_result(
        ResultReport(delivery_id=alex_claimed[0]["delivery_id"], outcome="imported", stable_id=card.stable_id),
        principal={"user_id": alex.id, "bridge_id": "alex-bridge"},
        db=db_session,
    )

    await db_session.refresh(alex_records[0])
    assert alex_records[0].delivery_status == DeliveryStatus.IMPORTED.value
