from datetime import date, datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.usage import UsageRecord
from app.models.application import ApplicationCatalog, AppClassification
from app.models.study import StudySession, StudySchedule
from app.models.agent import AgentDecision
from app.models.device import Device
from app.schemas.report import DailyReportOut, WeeklyReportOut, AppBreakdownItem
from app.memory.memory_service import MemoryService

class ReportService:
    """
    Computes analytical aggregations, productivity reports,
    and long-term progress metrics for the FocusStudyAgent dashboard.
    """

    @staticmethod
    def get_daily_report(
        db: Session,
        user_id: str,
        report_date: Optional[date] = None
    ) -> DailyReportOut:
        target_date = report_date or date.today()

        # 1. Query all usage records for this user across all their devices on target_date
        records = db.query(UsageRecord).join(
            Device, Device.id == UsageRecord.device_id
        ).filter(
            Device.user_id == user_id,
            UsageRecord.usage_date == target_date
        ).all()

        total_usage_minutes = 0
        distracting_usage_minutes = 0
        apps_breakdown: List[AppBreakdownItem] = []

        # Known distracting defaults for robust categorization
        default_distracting = {
            "com.instagram.android", "com.zhiliaoapp.musically", "com.reddit.frontpage",
            "com.facebook.katana", "com.twitter.android", "com.snapchat.android", "com.netflix.mediaclient"
        }

        for rec in records:
            usage_mins = round(rec.duration_seconds / 60)
            total_usage_minutes += usage_mins

            app_meta = db.query(ApplicationCatalog).filter(
                ApplicationCatalog.package_name == rec.package_name
            ).first()

            user_class = db.query(AppClassification).filter(
                AppClassification.user_id == user_id,
                AppClassification.package_name == rec.package_name
            ).first()

            if user_class:
                classification = user_class.classification
            elif rec.package_name in default_distracting:
                classification = "DISTRACTING"
            else:
                classification = "NEUTRAL"

            friendly_name = app_meta.app_name if app_meta else rec.package_name.split(".")[-1].capitalize()

            if classification == "DISTRACTING":
                distracting_usage_minutes += usage_mins

            apps_breakdown.append(AppBreakdownItem(
                package_name=rec.package_name,
                name=friendly_name,
                classification=classification,
                usage_minutes=usage_mins
            ))

        # Sort breakdown by usage descending
        apps_breakdown.sort(key=lambda x: x.usage_minutes, reverse=True)

        # 2. Query study sessions for local calendar date (converted to naive UTC bounds)
        local_tz = datetime.now().astimezone().tzinfo
        local_start = datetime(target_date.year, target_date.month, target_date.day, 0, 0, 0, tzinfo=local_tz)
        local_end = local_start + timedelta(days=1)
        target_datetime_start = local_start.astimezone(timezone.utc).replace(tzinfo=None)
        target_datetime_end = local_end.astimezone(timezone.utc).replace(tzinfo=None)

        study_sessions_mins = db.query(func.sum(StudySession.duration_minutes)).filter(
            StudySession.user_id == user_id,
            StudySession.start_time >= target_datetime_start,
            StudySession.start_time < target_datetime_end
        ).scalar() or 0

        # Educational app time is also credited towards study time
        educational_mins = sum(a.usage_minutes for a in apps_breakdown if a.classification == "EDUCATIONAL")
        study_time_minutes = study_sessions_mins + educational_mins

        # 3. Interruption count for target date
        interruption_count = db.query(func.count(AgentDecision.id)).filter(
            AgentDecision.user_id == user_id,
            AgentDecision.action != "ALLOW",
            AgentDecision.timestamp >= target_datetime_start,
            AgentDecision.timestamp < target_datetime_end
        ).scalar() or 0

        # 4. Target study goal calculation
        schedules = db.query(StudySchedule).filter(
            StudySchedule.user_id == user_id,
            StudySchedule.is_active == True
        ).all()

        target_goal_minutes = 0
        for sch in schedules:
            try:
                sh, sm = map(int, sch.start_time.split(":"))
                eh, em = map(int, sch.end_time.split(":"))
                dur = (eh * 60 + em) - (sh * 60 + sm)
                if dur > 0:
                    target_goal_minutes += dur
            except Exception:
                pass

        if target_goal_minutes <= 0:
            target_goal_minutes = 120  # Default 2-hour daily study target

        goal_pct = min(100, round((study_time_minutes / target_goal_minutes) * 100))

        return DailyReportOut(
            date=target_date,
            total_usage_minutes=total_usage_minutes,
            distracting_usage_minutes=distracting_usage_minutes,
            study_time_minutes=study_time_minutes,
            interruption_count=interruption_count,
            goal_completion_percentage=goal_pct,
            applications_breakdown=apps_breakdown
        )

    @staticmethod
    def get_weekly_report(
        db: Session,
        user_id: str,
        end_date: Optional[date] = None
    ) -> WeeklyReportOut:
        end = end_date or date.today()
        # 7-day window ending on 'end'
        start = end - timedelta(days=6)

        day_labels: List[str] = []
        study_hours_list: List[float] = []
        distracting_hours_list: List[float] = []
        daily_completions: List[int] = []

        curr = start
        while curr <= end:
            day_labels.append(curr.strftime("%a"))  # Mon, Tue, etc.
            daily_rep = ReportService.get_daily_report(db, user_id, report_date=curr)

            study_hours_list.append(round(daily_rep.study_time_minutes / 60, 1))
            distracting_hours_list.append(round(daily_rep.distracting_usage_minutes / 60, 1))
            daily_completions.append(daily_rep.goal_completion_percentage)

            curr += timedelta(days=1)

        avg_completion = round(sum(daily_completions) / len(daily_completions)) if daily_completions else 0

        return WeeklyReportOut(
            days=day_labels,
            study_hours=study_hours_list,
            distracting_hours=distracting_hours_list,
            weekly_goal_completion=avg_completion
        )

    @staticmethod
    def get_learning_progress(db: Session, user_id: str) -> Dict[str, Any]:
        """
        Retrieves learning streaks, subject distributions, and memory insights.
        """
        return MemoryService.get_full_memory_context(db, user_id)
