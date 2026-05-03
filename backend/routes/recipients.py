from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import Recipient
from backend.services.bridge_token_service import BridgeTokenService
from backend.services.recipient_service import RecipientService


router = APIRouter(prefix="/api/v1/recipients", tags=["recipients"])


class CreateRecipientRequest(BaseModel):
    display_name: str
    default_deck: Optional[str] = None


class UpdateRecipientRequest(BaseModel):
    display_name: Optional[str] = None
    default_deck: Optional[str] = None
    is_active: Optional[bool] = None


class CreateTokenRequest(BaseModel):
    bridge_id: str


def serialize_recipient(recipient):
    return {
        "id": recipient.id,
        "display_name": recipient.display_name,
        "default_deck": recipient.default_deck,
        "is_active": recipient.is_active,
    }


@router.post("", status_code=201)
async def create_recipient(req: CreateRecipientRequest, db: AsyncSession = Depends(get_db)):
    service = RecipientService(db)
    recipient = await service.create_recipient(req.display_name, req.default_deck)
    return serialize_recipient(recipient)


@router.get("")
async def list_recipients(db: AsyncSession = Depends(get_db)):
    service = RecipientService(db)
    recipients = await service.list_recipients()
    return {"recipients": [serialize_recipient(recipient) for recipient in recipients]}


@router.patch("/{recipient_id}")
async def update_recipient(recipient_id: str, req: UpdateRecipientRequest, db: AsyncSession = Depends(get_db)):
    service = RecipientService(db)
    recipient = await service.update_recipient(recipient_id, req.display_name, req.default_deck, req.is_active)
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient not found")
    return serialize_recipient(recipient)


@router.delete("/{recipient_id}", status_code=204)
async def deactivate_recipient(recipient_id: str, db: AsyncSession = Depends(get_db)):
    service = RecipientService(db)
    ok = await service.deactivate_recipient(recipient_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Recipient not found")


@router.post("/{recipient_id}/tokens", status_code=201)
async def create_bridge_token(recipient_id: str, req: CreateTokenRequest, db: AsyncSession = Depends(get_db)):
    recipient = await db.get(Recipient, recipient_id)
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient not found")
    token_service = BridgeTokenService(db)
    return await token_service.create_token(recipient_id, req.bridge_id)


@router.get("/{recipient_id}/tokens")
async def list_bridge_tokens(recipient_id: str, db: AsyncSession = Depends(get_db)):
    recipient = await db.get(Recipient, recipient_id)
    if not recipient:
        raise HTTPException(status_code=404, detail="Recipient not found")
    token_service = BridgeTokenService(db)
    tokens = await token_service.list_tokens(recipient_id)
    return {"tokens": [{"id": token.id, "bridge_id": token.bridge_id, "is_active": token.is_active} for token in tokens]}
