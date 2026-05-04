from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import User
from backend.services.bridge_token_service import BridgeTokenService
from backend.services.user_service import UserService


router = APIRouter(prefix="/api/v1/users", tags=["users"])


class CreateUserRequest(BaseModel):
    display_name: str
    default_deck: Optional[str] = None


class UpdateUserRequest(BaseModel):
    display_name: Optional[str] = None
    default_deck: Optional[str] = None
    is_active: Optional[bool] = None


class CreateTokenRequest(BaseModel):
    bridge_id: str


def serialize_user(user):
    return {
        "id": user.id,
        "display_name": user.display_name,
        "default_deck": user.default_deck,
        "is_active": user.is_active,
    }


@router.post("", status_code=201)
async def create_user(req: CreateUserRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    user = await service.create_user(req.display_name, req.default_deck)
    return serialize_user(user)


@router.get("")
async def list_users(db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    users = await service.list_users()
    return {"users": [serialize_user(user) for user in users]}


@router.patch("/{user_id}")
async def update_user(user_id: str, req: UpdateUserRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    user = await service.update_user(user_id, req.display_name, req.default_deck, req.is_active)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return serialize_user(user)


@router.delete("/{user_id}", status_code=204)
async def deactivate_user(user_id: str, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    ok = await service.deactivate_user(user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="User not found")


@router.post("/{user_id}/tokens", status_code=201)
async def create_bridge_token(user_id: str, req: CreateTokenRequest, db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    token_service = BridgeTokenService(db)
    return await token_service.create_token(user_id, req.bridge_id)


@router.get("/{user_id}/tokens")
async def list_bridge_tokens(user_id: str, db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    token_service = BridgeTokenService(db)
    tokens = await token_service.list_tokens(user_id)
    return {"tokens": [{"id": token.id, "bridge_id": token.bridge_id, "is_active": token.is_active} for token in tokens]}
