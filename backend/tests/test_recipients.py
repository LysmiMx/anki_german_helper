import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.db.database import get_db
from backend.domain.models import Base, DeliveryRecord, GeneratedCard, InputItem, Recipient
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
    session = SessionModel(id=str(uuid.uuid4()), owner_id="owner-1")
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


async def create_recipient(db_session, display_name: str, is_owner: bool = False) -> Recipient:
    recipient = Recipient(id=str(uuid.uuid4()), display_name=display_name, is_owner=is_owner)
    db_session.add(recipient)
    await db_session.commit()
    return recipient


async def test_create_recipient(client) -> None:
    response = await client.post(
        "/api/v1/recipients",
        json={"display_name": "Friend", "default_deck": "Deutsch::Friend"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"]
    assert data["display_name"] == "Friend"
    assert data["default_deck"] == "Deutsch::Friend"
    assert data["is_active"] is True


async def test_list_recipients(client, db_session) -> None:
    first = await create_recipient(db_session, "Owner", is_owner=True)
    second = await create_recipient(db_session, "Friend")

    response = await client.get("/api/v1/recipients")

    assert response.status_code == 200
    recipients = response.json()["recipients"]
    ids = {recipient["id"] for recipient in recipients}
    assert {first.id, second.id}.issubset(ids)


async def test_update_recipient_display_name(client, db_session) -> None:
    recipient = await create_recipient(db_session, "Friend")

    response = await client.patch(f"/api/v1/recipients/{recipient.id}", json={"display_name": "Best Friend"})

    assert response.status_code == 200
    assert response.json()["display_name"] == "Best Friend"
    await db_session.refresh(recipient)
    assert recipient.display_name == "Best Friend"


async def test_deactivate_recipient(client, db_session) -> None:
    recipient = await create_recipient(db_session, "Friend")

    response = await client.delete(f"/api/v1/recipients/{recipient.id}")

    await db_session.refresh(recipient)

    assert response.status_code == 204
    assert recipient.is_active is False


async def test_create_bridge_token_for_recipient(client, db_session) -> None:
    recipient = await create_recipient(db_session, "Friend")

    response = await client.post(f"/api/v1/recipients/{recipient.id}/tokens", json={"bridge_id": "friend-bridge"})

    assert response.status_code == 201
    data = response.json()
    assert data["recipient_id"] == recipient.id
    assert data["bridge_id"] == "friend-bridge"
    assert data["token"]
    assert data["is_active"] is True


async def test_list_bridge_tokens_excludes_plaintext_token(client, db_session) -> None:
    recipient = await create_recipient(db_session, "Friend")
    created = await BridgeTokenService(db_session).create_token(recipient.id, "friend-bridge")

    response = await client.get(f"/api/v1/recipients/{recipient.id}/tokens")

    assert response.status_code == 200
    tokens = response.json()["tokens"]
    assert tokens == [{"id": created["id"], "bridge_id": "friend-bridge", "is_active": True}]
    assert "token" not in tokens[0]


async def test_friend_token_cannot_claim_owner_records(client, db_session) -> None:
    owner = await create_recipient(db_session, "Owner", is_owner=True)
    friend = await create_recipient(db_session, "Friend")
    card = await create_card(db_session)
    db_session.add(
        DeliveryRecord(
            id=str(uuid.uuid4()),
            card_id=card.id,
            recipient_id=owner.id,
            delivery_status=DeliveryStatus.PENDING.value,
            attempt_count=0,
        )
    )
    token = await BridgeTokenService(db_session).create_token(friend.id, "friend-bridge")

    response = await client.post(
        "/api/v1/bridge/claims",
        headers={"Authorization": f"Bearer {token['token']}"},
        json={"bridge_id": "friend-bridge", "max_records": 10},
    )

    assert response.status_code == 200
    assert response.json() == {"records": []}
    assert await claim_pending_records(db_session, friend.id, "friend-bridge") == []


async def test_send_to_two_recipients_creates_two_records(db_session) -> None:
    owner = await create_recipient(db_session, "Owner", is_owner=True)
    friend = await create_recipient(db_session, "Friend")
    card = await create_card(db_session)

    result = await SendService(db_session).send_cards([card.id], [owner.id, friend.id])
    records = (
        await db_session.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card.id))
    ).scalars().all()

    assert result == {"created_delivery_records": 2}
    assert len(records) == 2
    assert {record.recipient_id for record in records} == {owner.id, friend.id}
    assert {record.delivery_status for record in records} == {DeliveryStatus.PENDING.value}


async def test_owner_imported_friend_still_pending(db_session) -> None:
    owner = await create_recipient(db_session, "Owner", is_owner=True)
    friend = await create_recipient(db_session, "Friend")
    card = await create_card(db_session)
    owner_record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=card.id,
        recipient_id=owner.id,
        delivery_status=DeliveryStatus.IMPORTING.value,
        attempt_count=1,
    )
    friend_record = DeliveryRecord(
        id=str(uuid.uuid4()),
        card_id=card.id,
        recipient_id=friend.id,
        delivery_status=DeliveryStatus.PENDING.value,
        attempt_count=0,
    )
    db_session.add_all([owner_record, friend_record])
    await db_session.commit()

    await report_result(
        ResultReport(delivery_id=owner_record.id, outcome="imported", stable_id=card.stable_id),
        recipient_id=owner.id,
        db=db_session,
    )
    await db_session.refresh(owner_record)
    await db_session.refresh(friend_record)

    assert owner_record.delivery_status == DeliveryStatus.IMPORTED.value
    assert friend_record.delivery_status == DeliveryStatus.PENDING.value
