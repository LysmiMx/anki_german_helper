import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import BridgeToken
from backend.services.bridge_auth import hash_token


class BridgeTokenService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_token(self, recipient_id: str, bridge_id: str) -> dict:
        """Generate a new Bridge token for a recipient. Returns plaintext token once."""
        plaintext = secrets.token_urlsafe(32)
        token = BridgeToken(
            id=str(uuid.uuid4()),
            token_hash=hash_token(plaintext),
            recipient_id=recipient_id,
            bridge_id=bridge_id,
            is_active=True,
        )
        self.db.add(token)
        await self.db.commit()
        return {
            "id": token.id,
            "recipient_id": recipient_id,
            "bridge_id": bridge_id,
            "token": plaintext,
            "is_active": True,
        }

    async def list_tokens(self, recipient_id: str) -> list[BridgeToken]:
        result = await self.db.execute(select(BridgeToken).where(BridgeToken.recipient_id == recipient_id))
        return list(result.scalars().all())

    async def deactivate_token(self, token_id: str) -> bool:
        token = await self.db.get(BridgeToken, token_id)
        if not token:
            return False
        token.is_active = False
        await self.db.commit()
        return True
