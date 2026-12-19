from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.models import (
    StudySession,
    StudySchedule,
    AgentDecision,
    AgentAction,
    Restriction,
    AppClassification
)
from app.monitoring.usage_service import UsageMonitoringService
from app.config.settings import settings

class DashboardService:
    @staticmethod
    def get_dashboard_summary(db: Session, user_id: str) -> Dict[str, Any]:
        local_tz = ZoneInfo(settings.DEFAULT_TIMEZONE)
        today = datetime.now(local_tz).date()
        now_dt = datetime.now(local_tz)
        current_time_str = now_dt.strftime("%H:%M")
        day_abbr = now_dt.strftime("%a")

        # 1. Fetch usage metrics today
        usage_data = UsageMonitoringService.get_daily_usage_summary(db, user_id, today)
        total_usage_mins = usage_data["total_usage_minutes"]
        distracting_mins = usage_data["distracting_minutes"]
        educational_mins = usage_data["educational_minutes"]
        unrestricted_mins = usage_data["unrestricted_minutes"]

        # 2. Calculate remaining distracting limit
        # Sum limits of configured distracting apps
        limits = db.query(AppClassification.daily_limit_minutes).filter(
            AppClassification.user_id == user_id,
            AppClassification.classification == "DISTRACTING",
            AppClassification.daily_limit_minutes > 0
        ).all()
        total_limit_budget = sum(l[0] for l in limits) if limits else 120 # Default 2 hours if not set
        remaining_limit = total_limit_budget - distracting_mins

        # 3. Verified study time today (from completed/ongoing study sessions + educational apps)
        sessions_today = db.query(StudySession).filter(
            StudySession.user_id == user_id,
            func.date(StudySession.start_time) == today
        ).all()
        study_session_mins = sum(s.duration_minutes for s in sessions_today)
        total_study_mins = study_session_mins + educational_mins

        # 4. Interruption count today
        interruption_count = db.query(AgentAction).join(AgentDecision).filter(
            AgentDecision.user_id == user_id,
            AgentAction.action_type == "INTERRUPT",
            func.date(AgentAction.created_at) == today
        ).count()

        # 5. Active Study Session
        active_sess = db.query(StudySession).filter(
            StudySession.user_id == user_id,
            StudySession.is_completed == False
        ).order_by(desc(StudySession.start_time)).first()

        active_session_payload = None
        if active_sess:
            active_session_payload = {
                "session_id": active_sess.id,
                "is_active": True,
                "subject": active_sess.subject,
                "start_time": active_sess.start_time.isoformat(),
                "resource_name": active_sess.resource.name if active_sess.resource else None
            }

        # 6. Upcoming or current schedule today
        schedules = db.query(StudySchedule).filter(
            StudySchedule.user_id == user_id,
            StudySchedule.is_active == True
        ).all()

        upcoming_sch = None
        for s in schedules:
            active_days = [d.strip() for d in s.days_of_week.split(",")]
            if day_abbr in active_days:
                if s.end_time >= current_time_str:
                    upcoming_sch = {
                        "subject": s.subject,
                        "start_time": s.start_time,
                        "end_time": s.end_time,
                        "break_interval_minutes": s.break_interval_minutes
                    }
                    break

        # 7. Recent Agent Decisions (last 10)
        recent_decisions_db = db.query(AgentDecision).filter(
            AgentDecision.user_id == user_id
        ).order_by(desc(AgentDecision.timestamp)).limit(10).all()

        decisions_list = []
        for d in recent_decisions_db:
            has_executed = any(a.status == "EXECUTED" for a in d.actions)
            decisions_list.append({
                "id": d.id,
                "timestamp": d.timestamp.isoformat(),
                "package_name": d.package_name,
                "application_name": d.package_name.split(".")[-1].capitalize() if d.package_name else "System",
                "action": d.action,
                "explanation": d.explanation,
                "rule_triggered": d.rule_triggered,
                "executed": has_executed
            })

        return {
            "total_usage_today_minutes": total_usage_mins,
            "distracting_usage_today_minutes": distracting_mins,
            "remaining_limit_minutes": remaining_limit,
            "total_study_time_minutes": total_study_mins,
            "interruption_count": interruption_count,
            "active_session": active_session_payload,
            "upcoming_schedule": upcoming_sch,
            "recent_decisions": decisions_list,
            "usage_breakdown": {
                "distracting_minutes": distracting_mins,
                "educational_minutes": educational_mins,
                "unrestricted_minutes": unrestricted_mins
            }
        }
