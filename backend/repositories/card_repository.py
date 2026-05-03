from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import GeneratedCard, GenerationJob, ItemGenerationError


class CardRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add_generation_job(self, job: GenerationJob) -> GenerationJob:
        self.db.add(job)
        await self.db.flush()
        return job

    async def get_generation_job(self, job_id: str) -> GenerationJob | None:
        return await self.db.get(GenerationJob, job_id)

    async def add_generated_card(self, card: GeneratedCard) -> GeneratedCard | None:
        """Insert card; return None (duplicate skipped) on stable_id conflict."""
        try:
            async with self.db.begin_nested():
                self.db.add(card)
        except IntegrityError:
            return None
        return card

    async def add_item_error(self, error: ItemGenerationError) -> ItemGenerationError:
        self.db.add(error)
        await self.db.flush()
        return error

    async def list_cards_for_job_session(self, session_id: str) -> list[GeneratedCard]:
        result = await self.db.execute(select(GeneratedCard).where(GeneratedCard.session_id == session_id))
        return list(result.scalars().all())

    async def list_errors_for_job(self, job_id: str) -> list[ItemGenerationError]:
        result = await self.db.execute(select(ItemGenerationError).where(ItemGenerationError.job_id == job_id))
        return list(result.scalars().all())
