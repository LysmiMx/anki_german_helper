from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.database import get_db
from backend.domain.models import DeliveryRecord
from backend.domain.statuses import DeliveryStatus
from backend.services.bridge_auth import get_user_from_token
from backend.services.claim_lease import claim_pending_records


router = APIRouter(prefix="/api/v1/bridge", tags=["bridge"])


async def get_bridge_principal(authorization: str = Header(...), db: AsyncSession = Depends(get_db)) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    token = authorization[7:]
    principal = await get_user_from_token(db, token)
    if not principal:
        raise HTTPException(status_code=401, detail="Invalid or inactive Bridge token")
    return principal


class ReadinessReport(BaseModel):
    bridge_id: str
    anki_connect: str
    note_type: str
    deck: str
    ready: bool


class ClaimRequest(BaseModel):
    bridge_id: str
    max_records: int = 10


class ResultReport(BaseModel):
    delivery_id: str
    outcome: str
    stable_id: str
    error: Optional[str] = None


@router.post("/readiness")
async def report_readiness(report: ReadinessReport, principal: dict = Depends(get_bridge_principal)):
    return {"status": "ok", "user_id": principal["user_id"]}


@router.post("/claims")
async def claim_records(
    req: ClaimRequest,
    principal: dict = Depends(get_bridge_principal),
    db: AsyncSession = Depends(get_db),
):
    records = await claim_pending_records(db, principal["user_id"], req.bridge_id, req.max_records)
    return {"records": records}


@router.post("/results")
async def report_result(
    report: ResultReport,
    principal: dict = Depends(get_bridge_principal),
    db: AsyncSession = Depends(get_db),
):
    record = await db.get(DeliveryRecord, report.delivery_id)
    if not record:
        raise HTTPException(status_code=404, detail="Delivery record not found")
    if record.recipient_user_id != principal["user_id"]:
        raise HTTPException(status_code=403, detail="Not authorized for this delivery record")

    if report.outcome == "imported":
        record.delivery_status = DeliveryStatus.IMPORTED.value
    elif report.outcome == "failed":
        record.delivery_status = DeliveryStatus.FAILED.value
        record.error_message = report.error
    elif report.outcome == "duplicate_skipped":
        record.delivery_status = DeliveryStatus.DUPLICATE_SKIPPED.value
    else:
        raise HTTPException(status_code=400, detail=f"Unknown outcome: {report.outcome}")

    await db.commit()
    return {"accepted": 1, "delivery_id": record.id, "status": record.delivery_status}
