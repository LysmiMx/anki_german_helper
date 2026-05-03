import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import Recipient


class RecipientService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_recipient(self, display_name: str, default_deck: str | None = None) -> Recipient:
        recipient = Recipient(
            id=str(uuid.uuid4()),
            display_name=display_name,
            default_deck=default_deck,
            is_active=True,
        )
        self.db.add(recipient)
        await self.db.commit()
        await self.db.refresh(recipient)
        return recipient

    async def list_recipients(self) -> list[Recipient]:
        result = await self.db.execute(select(Recipient))
        return list(result.scalars().all())

    async def update_recipient(
        self,
        recipient_id: str,
        display_name: str | None = None,
        default_deck: str | None = None,
        is_active: bool | None = None,
    ) -> Recipient | None:
        recipient = await self.db.get(Recipient, recipient_id)
        if not recipient:
            return None
        if display_name is not None:
            recipient.display_name = display_name
        if default_deck is not None:
            recipient.default_deck = default_deck
        if is_active is not None:
            recipient.is_active = is_active
        await self.db.commit()
        await self.db.refresh(recipient)
        return recipient

    async def deactivate_recipient(self, recipient_id: str) -> bool:
        recipient = await self.db.get(Recipient, recipient_id)
        if not recipient:
            return False
        recipient.is_active = False
        await self.db.commit()
        return True
