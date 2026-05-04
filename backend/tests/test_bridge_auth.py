import uuid

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.domain.models import Base, BridgeToken, User
from backend.services.bridge_auth import get_user_from_token, hash_token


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
async def test_valid_token_returns_user_principal(db_session) -> None:
    user = User(id=str(uuid.uuid4()), display_name="Maxim")
    db_session.add(user)
    db_session.add(
        BridgeToken(
            id=str(uuid.uuid4()),
            token_hash=hash_token("mytoken"),
            user_id=user.id,
            bridge_id="bridge-1",
            is_active=True,
        )
    )
    await db_session.commit()

    assert await get_user_from_token(db_session, "mytoken") == {"user_id": user.id, "bridge_id": "bridge-1"}


@pytest.mark.asyncio
async def test_valid_token_returns_bridge_id(db_session) -> None:
    user = User(id=str(uuid.uuid4()), display_name="Alex")
    db_session.add(user)
    db_session.add(
        BridgeToken(
            id=str(uuid.uuid4()),
            token_hash=hash_token("mytoken"),
            user_id=user.id,
            bridge_id="bridge-1",
            is_active=True,
        )
    )
    await db_session.commit()

    result = await get_user_from_token(db_session, "mytoken")
    assert result is not None
    assert result["bridge_id"] == "bridge-1"


@pytest.mark.asyncio
async def test_invalid_token_returns_none(db_session) -> None:
    assert await get_user_from_token(db_session, "wrongtoken") is None


@pytest.mark.asyncio
async def test_inactive_token_returns_none(db_session) -> None:
    user = User(id=str(uuid.uuid4()), display_name="Maxim")
    db_session.add(user)
    db_session.add(
        BridgeToken(
            id=str(uuid.uuid4()),
            token_hash=hash_token("mytoken"),
            user_id=user.id,
            bridge_id="bridge-1",
            is_active=False,
        )
    )
    await db_session.commit()

    assert await get_user_from_token(db_session, "mytoken") is None
