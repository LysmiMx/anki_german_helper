import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.db.database import get_db
from backend.domain.models import Session as SessionModel
from backend.repositories.session_repository import SessionRepository


router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


def serialize_session(session: SessionModel) -> dict:
    return {
        "id": session.id,
        "created_by_user_id": session.created_by_user_id,
        "status": session.status,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
    }


@router.post("", status_code=201)
async def create_session(db: AsyncSession = Depends(get_db)) -> dict:
    session = SessionModel(id=str(uuid.uuid4()), created_by_user_id=settings.user_id, status="active")
    await SessionRepository(db).add(session)
    await db.commit()
    await db.refresh(session)
    return serialize_session(session)


@router.get("/{session_id}")
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    session = await SessionRepository(db).get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return serialize_session(session)
