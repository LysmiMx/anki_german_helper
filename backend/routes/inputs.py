import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import InputItem
from backend.domain.statuses import WordType
from backend.repositories.session_repository import SessionRepository
from backend.services.card_generation import CardGenerationService, process_job_in_new_session


router = APIRouter(prefix="/api/v1/sessions", tags=["inputs"])


class InputItemRequest(BaseModel):
    word: str = Field(min_length=1)
    context: str | None = None
    word_type: WordType = WordType.AUTO


class BulkInputRequest(BaseModel):
    items: list[InputItemRequest] = Field(min_length=1)


@router.post("/{session_id}/inputs", status_code=202)
async def add_inputs(
    session_id: str,
    payload: BulkInputRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> dict:
    repo = SessionRepository(db)
    session = await repo.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    items = [
        InputItem(
            id=str(uuid.uuid4()),
            session_id=session_id,
            word=item.word,
            context=item.context,
            word_type_override=item.word_type.value,
        )
        for item in payload.items
    ]
    await repo.add_input_items(items)
    await db.commit()

    service = CardGenerationService(db=db)
    job = await service.create_job(session_id, items)
    background_tasks.add_task(process_job_in_new_session, job.id, [item.id for item in items])

    return {"job_id": job.id, "session_id": session_id, "item_count": len(items), "status": job.status}

