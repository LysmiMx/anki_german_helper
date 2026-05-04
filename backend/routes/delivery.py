from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import DeliveryRecord, GeneratedCard


router = APIRouter(prefix="/api/v1/sessions", tags=["delivery"])


@router.get("/{session_id}/delivery")
async def get_delivery_status(session_id: str, db: AsyncSession = Depends(get_db)):
    cards_result = await db.execute(select(GeneratedCard).where(GeneratedCard.session_id == session_id))
    cards = cards_result.scalars().all()

    result = []
    for card in cards:
        records_result = await db.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card.id))
        records = records_result.scalars().all()
        result.append(
            {
                "card_id": card.id,
                "stable_id": card.stable_id,
                "review_status": card.review_status,
                "delivery_records": [
                    {
                        "delivery_id": record.id,
                        "recipient_user_id": record.recipient_user_id,
                        "status": record.delivery_status,
                        "attempt_count": record.attempt_count,
                        "error_message": record.error_message,
                    }
                    for record in records
                ],
            }
        )
    return {"cards": result}
