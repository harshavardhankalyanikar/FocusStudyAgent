from datetime import date
from typing import Optional, Dict, Any, Literal
from fastapi import APIRouter, Depends, Query, HTTPException, Response, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.authorization.rbac import require_permission, CurrentActor
from app.schemas.report import (
    DailyReportOut,
    WeeklyReportOut,
    LookerConfigOut,
    LookerConfigUpdate,
    LookerExploreSummaryOut,
    LookMLProjectOut,
)
from app.services.report_service import ReportService
from app.services.looker_service import LookerService
from app.scheduling.scheduler_service import get_scheduler_status, trigger_job_now

router = APIRouter(prefix="/reports", tags=["Analytics & Reports"])

@router.get("/daily", response_model=DailyReportOut)
def get_daily_report(
    target_date: Optional[date] = Query(None, description="Optional target date for daily report (defaults to today)"),
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """
    Returns daily screen time, distracting time, study time,
    goal completion percentage, and application-by-application usage breakdown.
    """
    return ReportService.get_daily_report(db, actor.user_id, target_date)

@router.get("/weekly", response_model=WeeklyReportOut)
def get_weekly_report(
    end_date: Optional[date] = Query(None, description="End date of 7-day reporting window (defaults to today)"),
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """
    Returns 7-day trends comparing daily study hours vs distracting hours,
    along with average weekly goal completion rate.
    """
    return ReportService.get_weekly_report(db, actor.user_id, end_date)

@router.get("/learning-progress")
def get_learning_progress(
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
) -> Dict[str, Any]:
    """
    Returns cognitive memory insights: active study streaks, total hours,
    subject distributions, and resource engagement metrics.
    """
    return ReportService.get_learning_progress(db, actor.user_id)

@router.get("/scheduler/status")
def get_scheduler_info(
    actor: CurrentActor = Depends(require_permission("settings:manage"))
) -> Dict[str, Any]:
    """
    Returns the running state and registered scheduled jobs of the APScheduler service.
    """
    return get_scheduler_status()

@router.post("/scheduler/trigger/{job_id}")
def trigger_scheduled_job(
    job_id: str,
    actor: CurrentActor = Depends(require_permission("settings:manage"))
) -> Dict[str, Any]:
    """
    Manually triggers execution of a scheduled maintenance job (Owner only).
    """
    success = trigger_job_now(job_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scheduled job '{job_id}' not found or cannot be triggered manually."
        )
    return {
        "success": True,
        "message": f"Successfully triggered scheduled job '{job_id}'."
    }


@router.get("/looker/summary", response_model=LookerExploreSummaryOut)
def get_looker_summary(
    explore: str = Query("usage_records", description="LookML explore: usage_records, agent_decisions, or study_sessions"),
    days: int = Query(30, ge=1, le=365, description="Lookback window in days"),
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """Returns Looker-compatible Explore dataset, KPI metrics, and LookML field metadata."""
    return LookerService.get_explore_summary(db, actor.user_id, explore=explore, days=days)


@router.get("/looker/export")
def export_looker_dataset(
    explore: str = Query("usage_records", description="LookML explore to export"),
    format: Literal["csv", "json"] = Query("csv", description="Export format: csv or json"),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """Exports user-scoped FocusStudyAgent analytics in sanitized CSV or JSON for Looker Studio / BI."""
    payload, media_type, filename = LookerService.export_dataset(
        db, actor.user_id, explore=explore, export_format=format, days=days
    )
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/looker/lookml", response_model=LookMLProjectOut)
def get_lookml_project(
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """Returns the repository LookML manifest, models, views, and dashboard definitions."""
    return LookerService.get_lookml_project()


@router.get("/looker/config", response_model=LookerConfigOut)
def get_looker_config(
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("reports:view"))
):
    """Retrieves the user's Looker BI / Looker Studio connection settings."""
    return LookerService.get_config(db, actor.user_id)


@router.put("/looker/config", response_model=LookerConfigOut)
def update_looker_config(
    payload: LookerConfigUpdate,
    db: Session = Depends(get_db),
    actor: CurrentActor = Depends(require_permission("settings:manage"))
):
    """Updates Looker BI / Looker Studio embed and instance URLs (HTTPS Looker domains only)."""
    return LookerService.update_config(
        db, actor.user_id, instance_url=payload.instance_url, embed_url=payload.embed_url
    )
