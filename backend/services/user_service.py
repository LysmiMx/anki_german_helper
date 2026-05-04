import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import User


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_user(self, display_name: str, default_deck: str | None = None) -> User:
        user = User(
            id=str(uuid.uuid4()),
            display_name=display_name,
            default_deck=default_deck,
            is_active=True,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def list_users(self) -> list[User]:
        result = await self.db.execute(select(User))
        return list(result.scalars().all())

    async def update_user(
        self,
        user_id: str,
        display_name: str | None = None,
        default_deck: str | None = None,
        is_active: bool | None = None,
    ) -> User | None:
        user = await self.db.get(User, user_id)
        if not user:
            return None
        if display_name is not None:
            user.display_name = display_name
        if default_deck is not None:
            user.default_deck = default_deck
        if is_active is not None:
            user.is_active = is_active
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def deactivate_user(self, user_id: str) -> bool:
        user = await self.db.get(User, user_id)
        if not user:
            return False
        user.is_active = False
        await self.db.commit()
        return True
