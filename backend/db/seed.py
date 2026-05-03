"""
Seed minimal local development data:
- Owner recipient
- Owner settings with default deck metadata
- Test Bridge token (plaintext: "dev-bridge-token", stored as SHA-256 hash)
"""

import asyncio
import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.config import settings
from backend.domain.models import Base, BridgeToken, Recipient, Settings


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
        result = await session.execute(select(Recipient).where(Recipient.is_owner.is_(True)))
        existing = result.scalar_one_or_none()
        if existing:
            print("Already seeded, skipping.")
            await engine.dispose()
            return

        owner = Recipient(
            id=settings.owner_id,
            display_name=settings.owner_name,
            is_owner=True,
            is_active=True,
            default_deck=settings.default_deck,
        )
        session.add(owner)

        owner_settings = Settings(
            id=str(uuid.uuid4()),
            owner_id=settings.owner_id,
            username=settings.owner_name,
            default_deck=settings.default_deck,
            language="ru",
            difficulty_level="B1",
        )
        session.add(owner_settings)

        bridge_token = BridgeToken(
            id=str(uuid.uuid4()),
            recipient_id=settings.owner_id,
            token_hash=hash_token(DEV_BRIDGE_TOKEN),
            bridge_id=DEV_BRIDGE_ID,
            is_active=True,
        )
        session.add(bridge_token)

        await session.commit()
        print("Seeded: owner recipient, settings, bridge token.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
