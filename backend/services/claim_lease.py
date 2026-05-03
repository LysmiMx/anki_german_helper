from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domain.models import DeliveryRecord, GeneratedCard
from backend.domain.statuses import DeliveryStatus


LEASE_MINUTES = 5


async def claim_pending_records(
    db: AsyncSession,
    recipient_id: str,
    bridge_id: str,
    max_records: int = 10,
) -> list[dict]:
    now = datetime.now(timezone.utc)
    lease_expires = now + timedelta(minutes=LEASE_MINUTES)

    result = await db.execute(
        select(DeliveryRecord)
        .where(
            DeliveryRecord.recipient_id == recipient_id,
            or_(
                DeliveryRecord.delivery_status == DeliveryStatus.PENDING.value,
                and_(
                    DeliveryRecord.delivery_status == DeliveryStatus.IMPORTING.value,
                    DeliveryRecord.claim_lease_expires_at < now,
                ),
            ),
        )
        .limit(max_records)
    )
    records = result.scalars().all()

    claimed = []
    for record in records:
        record.delivery_status = DeliveryStatus.IMPORTING.value
        record.claimed_by_bridge_id = bridge_id
        record.claim_lease_expires_at = lease_expires
        record.attempt_count = (record.attempt_count or 0) + 1

        card = await db.get(GeneratedCard, record.card_id)
        if card:
            claimed.append(
                {
                    "delivery_id": record.id,
                    "card_id": card.id,
                    "stable_id": card.stable_id,
                    "front": card.front,
                    "back": card.back,
                    "source": card.source,
                    "tags": card.tags,
                    "lease_expires_at": lease_expires.isoformat(),
                }
            )

    await db.commit()
    return claimed
