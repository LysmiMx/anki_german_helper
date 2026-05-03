import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import DeliveryRecord, GeneratedCard
from backend.domain.statuses import CardReviewStatus, DeliveryStatus


class SendService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def send_cards(self, card_ids: list[str], recipient_ids: list[str]) -> dict:
        result = await self.db.execute(select(GeneratedCard).where(GeneratedCard.id.in_(card_ids)))
        cards = result.scalars().all()

        non_approved = [card for card in cards if card.review_status != CardReviewStatus.APPROVED.value]
        if non_approved:
            raise ValueError(f"Cards not approved: {[card.id for card in non_approved]}")

        created = 0
        for card in cards:
            for recipient_id in recipient_ids:
                existing = (
                    await self.db.execute(
                        select(DeliveryRecord).where(
                            DeliveryRecord.card_id == card.id,
                            DeliveryRecord.recipient_id == recipient_id,
                        )
                    )
                ).scalar_one_or_none()
                if existing:
                    continue

                self.db.add(
                    DeliveryRecord(
                        id=str(uuid.uuid4()),
                        card_id=card.id,
                        recipient_id=recipient_id,
                        delivery_status=DeliveryStatus.PENDING.value,
                        attempt_count=0,
                    )
                )
                created += 1

        await self.db.commit()
        return {"created_delivery_records": created}
