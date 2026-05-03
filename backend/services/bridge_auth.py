import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import BridgeToken


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def get_recipient_from_token(db: AsyncSession, token: str) -> str | None:
    token_hash = hash_token(token)
    result = await db.execute(
        select(BridgeToken).where(
            BridgeToken.token_hash == token_hash,
            BridgeToken.is_active == True,
        )
    )
    bridge_token = result.scalar_one_or_none()
    return bridge_token.recipient_id if bridge_token else None
