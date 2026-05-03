from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import InputItem, Session


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, session_id: str) -> Session | None:
        return await self.db.get(Session, session_id)

    async def add(self, session: Session) -> Session:
        self.db.add(session)
        await self.db.flush()
        return session

    async def add_input_items(self, items: list[InputItem]) -> list[InputItem]:
        self.db.add_all(items)
        await self.db.flush()
        return items

    async def list_input_items(self, session_id: str) -> list[InputItem]:
        result = await self.db.execute(select(InputItem).where(InputItem.session_id == session_id))
        return list(result.scalars().all())
