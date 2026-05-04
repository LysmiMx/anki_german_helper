import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import BridgeToken


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def get_user_from_token(db: AsyncSession, token: str) -> dict | None:
    token_hash = hash_token(token)
    result = await db.execute(
        select(BridgeToken).where(
            BridgeToken.token_hash == token_hash,
            BridgeToken.is_active == True,
        )
    )
    bridge_token = result.scalar_one_or_none()
    if not bridge_token:
        return None
    return {"user_id": bridge_token.user_id, "bridge_id": bridge_token.bridge_id}
