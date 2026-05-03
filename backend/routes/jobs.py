from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.repositories.card_repository import CardRepository


router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    repo = CardRepository(db)
    job = await repo.get_generation_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found")
    return {
        "id": job.id,
        "session_id": job.session_id,
        "status": job.status,
        "total_items": job.total_items,
        "processed_items": job.processed_items,
        "error_count": job.error_count,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }
