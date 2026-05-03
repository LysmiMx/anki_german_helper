from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import DeliveryRecord
from backend.domain.statuses import DeliveryStatus


router = APIRouter(prefix="/api/v1/cards", tags=["retry"])


@router.post("/{card_id}/retry", status_code=202)
async def retry_delivery(card_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DeliveryRecord).where(DeliveryRecord.card_id == card_id))
    records = result.scalars().all()

    if not records:
        raise HTTPException(status_code=404, detail="No delivery records found for card")

    retried = 0
    for record in records:
        if record.delivery_status == DeliveryStatus.FAILED.value:
            record.delivery_status = DeliveryStatus.PENDING.value
            record.error_message = None
            retried += 1
        elif record.delivery_status in (
            DeliveryStatus.IMPORTED.value,
            DeliveryStatus.PENDING.value,
            DeliveryStatus.DUPLICATE_SKIPPED.value,
        ):
            raise HTTPException(status_code=409, detail=f"Cannot retry delivery with status {record.delivery_status}")

    await db.commit()
    return {"retried": retried}
