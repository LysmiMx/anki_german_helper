from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import GeneratedCard
from backend.domain.statuses import CardReviewStatus


router = APIRouter(prefix="/api/v1", tags=["cards"])


class CardUpdateRequest(BaseModel):
    action: Optional[str] = None
    front: Optional[str] = None
    back: Optional[str] = None


class BulkApproveRequest(BaseModel):
    card_ids: list[str]


def card_to_dict(card: GeneratedCard) -> dict:
    return {
        "id": card.id,
        "session_id": card.session_id,
        "input_item_id": card.input_item_id,
        "stable_id": card.stable_id,
        "card_type": card.card_type,
        "front": card.front,
        "back": card.back,
        "review_status": card.review_status,
        "source": card.source,
        "tags": card.tags,
        "sense_hint": card.sense_hint,
        "meaning_hint_ru": card.meaning_hint_ru,
        "created_at": card.created_at.isoformat() if card.created_at else None,
        "updated_at": card.updated_at.isoformat() if card.updated_at else None,
    }


@router.get("/sessions/{session_id}/cards")
async def list_session_cards(session_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(GeneratedCard).where(GeneratedCard.session_id == session_id))
    cards = result.scalars().all()
    return {"cards": [card_to_dict(card) for card in cards]}


@router.patch("/cards/{card_id}")
async def update_card(card_id: str, req: CardUpdateRequest, db: AsyncSession = Depends(get_db)) -> dict:
    card = await db.get(GeneratedCard, card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    if req.front is not None:
        card.front = req.front
    if req.back is not None:
        card.back = req.back

    if req.action == "approve":
        if card.review_status not in (CardReviewStatus.NEEDS_REVIEW.value, CardReviewStatus.GENERATED.value):
            raise HTTPException(status_code=409, detail=f"Cannot approve card with status {card.review_status}")
        card.review_status = CardReviewStatus.APPROVED.value
    elif req.action == "reject":
        card.review_status = CardReviewStatus.REJECTED.value
    elif req.action is not None:
        raise HTTPException(status_code=400, detail="action must be approve or reject")

    await db.commit()
    await db.refresh(card)
    return card_to_dict(card)


@router.post("/sessions/{session_id}/cards/approve-selected")
async def approve_selected_cards(session_id: str, req: BulkApproveRequest, db: AsyncSession = Depends(get_db)) -> dict:
    """Approve a specific set of cards by ID. Only needs_review cards are transitioned."""
    if not req.card_ids:
        raise HTTPException(status_code=400, detail="card_ids must not be empty")
    result = await db.execute(
        select(GeneratedCard).where(
            GeneratedCard.session_id == session_id,
            GeneratedCard.id.in_(req.card_ids),
            GeneratedCard.review_status == CardReviewStatus.NEEDS_REVIEW.value,
        )
    )
    cards = result.scalars().all()
    for card in cards:
        card.review_status = CardReviewStatus.APPROVED.value
    await db.commit()
    return {"approved_count": len(cards)}
