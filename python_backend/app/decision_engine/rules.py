from dataclasses import dataclass
from datetime import datetime, date, timezone
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import (
    AppClassification,
    ApplicationCatalog,
    UsageRecord,
    Restriction,
    StudySchedule,
    StudySession
)

@dataclass
class PolicyEvaluationResult:
    should_interrupt: bool
    action: str              # 'INTERRUPT', 'ALLOW', 'LAUNCH_STUDY'
    reason: str
    rule_name: str
    package_name: str
    application_name: str
    preferred_subject: Optional[str] = None
    usage_minutes_today: int = 0
    threshold_minutes: int = 0

class ActiveStudySessionRule:
    """Prohibits any DISTRACTING application while an active study session is ongoing."""
    @staticmethod
    def evaluate(db: Session, user_id: str, package_name: str, classification: str, app_name: str) -> Optional[PolicyEvaluationResult]:
        active_session = db.query(StudySession).filter(
            StudySession.user_id == user_id,
            StudySession.is_completed == False
        ).order_by(StudySession.start_time.desc()).first()

        if active_session and classification == "DISTRACTING":
            return PolicyEvaluationResult(
                should_interrupt=True,
                action="INTERRUPT",
                reason=f"Blocked distracting app '{app_name}' during active study session: '{active_session.subject}'.",
                rule_name="ActiveStudySessionRule",
                package_name=package_name,
                application_name=app_name,
                preferred_subject=active_session.subject
            )
        return None

class ScheduledStudyBlockRule:
    """Enforces strict focus during configured daily study schedule windows."""
    @staticmethod
    def evaluate(db: Session, user_id: str, package_name: str, classification: str, app_name: str, current_dt: Optional[datetime] = None) -> Optional[PolicyEvaluationResult]:
        if classification != "DISTRACTING":
            return None

        now = current_dt or datetime.now(timezone.utc)
        current_time_str = now.strftime("%H:%M")
        day_abbr = now.strftime("%a") # Mon, Tue, etc.

        schedules = db.query(StudySchedule).filter(
            StudySchedule.user_id == user_id,
            StudySchedule.is_active == True
        ).all()

        for sch in schedules:
            active_days = [d.strip() for d in sch.days_of_week.split(",")]
            if day_abbr in active_days:
                if sch.start_time <= current_time_str <= sch.end_time:
                    # Check break interval logic if configured
                    return PolicyEvaluationResult(
                        should_interrupt=True,
                        action="INTERRUPT",
                        reason=f"Blocked distracting app '{app_name}' during scheduled focus block: '{sch.subject}' ({sch.start_time} - {sch.end_time}).",
                        rule_name="ScheduledStudyBlockRule",
                        package_name=package_name,
                        application_name=app_name,
                        preferred_subject=sch.subject
                    )
        return None

class DailyUsageThresholdRule:
    """Interrupts when today's cumulative usage exceeds the configured daily limit or restriction threshold."""
    @staticmethod
    def evaluate(db: Session, user_id: str, device_id: Optional[str], package_name: str, classification: str, app_name: str, today_date: Optional[date] = None) -> Optional[PolicyEvaluationResult]:
        target_date = today_date or date.today()

        # 1. Fetch total usage today in minutes
        query = db.query(func.coalesce(func.sum(UsageRecord.duration_seconds), 0)).filter(
            UsageRecord.package_name == package_name,
            UsageRecord.usage_date == target_date
        )
        if device_id:
            query = query.filter(UsageRecord.device_id == device_id)
        
        total_seconds = query.scalar() or 0
        usage_minutes = int(total_seconds // 60)

        # 2. Check AppClassification daily limit
        app_class = db.query(AppClassification).filter(
            AppClassification.user_id == user_id,
            AppClassification.package_name == package_name
        ).first()

        threshold = 60 # Default 60 min
        if app_class and app_class.daily_limit_minutes > 0:
            threshold = app_class.daily_limit_minutes

        # 3. Check specific Restriction threshold if defined
        restriction = db.query(Restriction).filter(
            Restriction.user_id == user_id,
            Restriction.package_name == package_name,
            Restriction.is_enabled == True
        ).first()
        if restriction:
            threshold = restriction.threshold_minutes

        # Check threshold breach
        if classification == "DISTRACTING" and usage_minutes >= threshold:
            return PolicyEvaluationResult(
                should_interrupt=True,
                action="INTERRUPT",
                reason=f"Daily usage for '{app_name}' reached {usage_minutes}m (Limit: {threshold}m). Interruption enforced.",
                rule_name="DailyUsageThresholdRule",
                package_name=package_name,
                application_name=app_name,
                usage_minutes_today=usage_minutes,
                threshold_minutes=threshold
            )

        return None
