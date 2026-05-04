"""
Seed minimal local development data:
- Default user
- User settings with default deck metadata
- Test Bridge token (plaintext: "dev-bridge-token", stored as SHA-256 hash)
"""

import asyncio
import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.config import settings
from backend.domain.models import Base, Bridge, BridgeToken, Settings, User


DEV_BRIDGE_TOKEN = "dev-bridge-token"
DEV_BRIDGE_ID = "owner-bridge-local"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def seed() -> None:
    engine = create_async_engine(settings.database_url, echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        result = await session.execute(select(User).where(User.id == settings.user_id))
        existing = result.scalar_one_or_none()
        if existing:
            print("Already seeded, skipping.")
            await engine.dispose()
            return

        user = User(
            id=settings.user_id,
            display_name=settings.user_name,
            is_active=True,
            default_deck=settings.default_deck,
        )
        session.add(user)

        user_settings = Settings(
            id=str(uuid.uuid4()),
            user_id=settings.user_id,
            username=settings.user_name,
            default_deck=settings.default_deck,
            language="ru",
            difficulty_level="B1",
        )
        session.add(user_settings)

        bridge = Bridge(
            id=str(uuid.uuid4()),
            user_id=settings.user_id,
            bridge_id=DEV_BRIDGE_ID,
            is_active=True,
        )
        session.add(bridge)

        bridge_token = BridgeToken(
            id=str(uuid.uuid4()),
            user_id=settings.user_id,
            token_hash=hash_token(DEV_BRIDGE_TOKEN),
            bridge_id=DEV_BRIDGE_ID,
            is_active=True,
        )
        session.add(bridge_token)

        await session.commit()
        print("Seeded: user, settings, bridge, bridge token.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
