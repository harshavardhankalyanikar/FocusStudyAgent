from typing import Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.dashboard_service import DashboardService
from app.authorization.rbac import get_current_actor, CurrentActor

router = APIRouter(tags=["Dashboard"])

@router.get("/dashboard")
def get_main_dashboard(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """
    Main overview dashboard endpoint consumed by the frontend.
    Returns today's usage, distracting hours, limits, study sessions,
    upcoming schedules, focus breakdown chart, and recent decisions.
    """
    summary = DashboardService.get_dashboard_summary(db, actor.user_id)
    return summary
