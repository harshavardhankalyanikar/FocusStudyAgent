from typing import Dict, Any, Optional
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Device
from app.schemas.usage import UsageIngestRequest, DailyUsageSummary
from app.monitoring.usage_service import UsageMonitoringService
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/usage", tags=["Usage Tracking"])

@router.post("/report")
def submit_usage_report(
    payload: UsageIngestRequest,
    actor: CurrentActor = Depends(require_permission("usage:submit")),
    db: Session = Depends(get_db)
):
    """
    Submits application usage statistics from a registered Android companion device.
    Aggregates duration, session counts, and triggers immediate policy evaluations.
    """
    device_id = actor.device_id
    if not device_id:
        # If submitted by owner directly, find or default to their primary device
        first_dev = db.query(Device).filter(Device.user_id == actor.user_id, Device.is_active == True).first()
        if not first_dev:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No registered device found for this account.")
        device_id = first_dev.id

    try:
        result = UsageMonitoringService.ingest_events(
            db=db,
            device_id=device_id,
            events=payload.events
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/daily", response_model=DailyUsageSummary)
def get_daily_usage(
    target_date: Optional[date] = None,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Returns today's aggregated mobile application usage summary."""
    summary = UsageMonitoringService.get_daily_usage_summary(db, actor.user_id, target_date)
    return summary
