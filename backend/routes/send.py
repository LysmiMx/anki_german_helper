from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.services.send_service import SendService


router = APIRouter(prefix="/api/v1/sessions", tags=["send"])


class SendRequest(BaseModel):
    card_ids: list[str]
    recipient_ids: list[str]


@router.post("/{session_id}/send", status_code=202)
async def send_cards(session_id: str, req: SendRequest, db: AsyncSession = Depends(get_db)):
    try:
        service = SendService(db)
        return await service.send_cards(req.card_ids, req.recipient_ids)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
