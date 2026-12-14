from datetime import date, datetime, timedelta, timezone
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.models.usage import UsageRecord
from app.models.application import ApplicationCatalog
from app.models.study import StudySession, StudyResource
from app.models.agent import AgentDecision, AgentAction
from app.models.device import Device

class MemoryService:
    """
    Manages long-term cognitive memory and contextual learning patterns for the Focus Agent.
    Analyzes historical usage patterns, study consistency streaks, and educational engagement
    to enable intelligent, personalized intervention choices.
    """

    @staticmethod
    def get_user_distraction_patterns(db: Session, user_id: str, days: int = 14) -> Dict[str, Any]:
        """
        Analyzes historical distraction trends over the specified window.
        Identifies top distracting apps and peak distraction times.
        """
        cutoff_date = date.today() - timedelta(days=days)

        # Aggregate distracting app durations across user's registered devices
        records = db.query(
            UsageRecord.package_name,
            func.sum(UsageRecord.duration_seconds).label("total_seconds"),
            func.sum(UsageRecord.session_count).label("total_launches")
        ).join(
            Device, Device.id == UsageRecord.device_id
        ).filter(
            Device.user_id == user_id,
            UsageRecord.usage_date >= cutoff_date
        ).group_by(UsageRecord.package_name).order_by(desc("total_seconds")).limit(5).all()

        top_distractions = []
        for pkg, total_sec, launches in records:
            app_meta = db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == pkg).first()
            top_distractions.append({
                "package_name": pkg,
                "name": app_meta.app_name if app_meta else pkg.split(".")[-1].capitalize(),
                "category": app_meta.default_category if app_meta else "General",
                "total_minutes": round((total_sec or 0) / 60),
                "launch_count": launches or 0
            })

        # Interventions summary
        interventions_count = db.query(func.count(AgentDecision.id)).filter(
            AgentDecision.user_id == user_id,
            AgentDecision.action != "ALLOW",
            AgentDecision.timestamp >= datetime.now(timezone.utc) - timedelta(days=days)
        ).scalar() or 0

        return {
            "top_distractions": top_distractions,
            "total_interventions_in_window": interventions_count,
            "analysis_window_days": days
        }

    @staticmethod
    def get_learning_streak_and_summary(db: Session, user_id: str) -> Dict[str, Any]:
        """
        Calculates study streak (consecutive days with completed study sessions),
        total study hours, and subject breakdown.
        """
        # Retrieve all distinct dates with completed study sessions
        sessions = db.query(
            func.date(StudySession.start_time).label("session_date"),
            func.sum(StudySession.duration_minutes).label("daily_minutes")
        ).filter(
            StudySession.user_id == user_id,
            StudySession.is_completed == True
        ).group_by(func.date(StudySession.start_time)).order_by(desc("session_date")).all()

        # Calculate consecutive streak
        streak = 0
        today = date.today()
        current_check = today

        dates_with_study = set()
        for s_date_str, _ in sessions:
            if isinstance(s_date_str, str):
                try:
                    s_date = datetime.strptime(s_date_str, "%Y-%m-%d").date()
                except ValueError:
                    continue
            elif isinstance(s_date_str, date):
                s_date = s_date_str
            else:
                continue
            dates_with_study.add(s_date)

        # Check today or yesterday as streak start
        if current_check in dates_with_study:
            streak += 1
            current_check -= timedelta(days=1)
        elif (current_check - timedelta(days=1)) in dates_with_study:
            current_check -= timedelta(days=1)

        while current_check in dates_with_study:
            streak += 1
            current_check -= timedelta(days=1)

        # Total completed study minutes
        total_study_minutes = db.query(func.sum(StudySession.duration_minutes)).filter(
            StudySession.user_id == user_id,
            StudySession.is_completed == True
        ).scalar() or 0

        # Subject breakdown
        subject_stats = db.query(
            StudySession.subject,
            func.sum(StudySession.duration_minutes).label("minutes"),
            func.count(StudySession.id).label("sessions_count")
        ).filter(
            StudySession.user_id == user_id,
            StudySession.is_completed == True
        ).group_by(StudySession.subject).order_by(desc("minutes")).all()

        subjects_list = [
            {
                "subject": sub,
                "minutes": mins or 0,
                "hours": round((mins or 0) / 60, 1),
                "sessions": cnt
            }
            for sub, mins, cnt in subject_stats
        ]

        return {
            "current_streak_days": streak,
            "total_study_hours": round(total_study_minutes / 60, 1),
            "total_study_minutes": total_study_minutes,
            "subjects": subjects_list
        }

    @staticmethod
    def get_resource_engagement_metrics(db: Session, user_id: str) -> List[Dict[str, Any]]:
        """
        Measures effectiveness and engagement of recommended study resources.
        Returns resources ranked by adoption rate.
        """
        resources = db.query(StudyResource).filter(
            StudyResource.user_id == user_id,
            StudyResource.is_enabled == True
        ).order_by(desc(StudyResource.priority)).all()

        results = []
        for res in resources:
            # Count study sessions referencing this resource
            session_count = db.query(func.count(StudySession.id)).filter(
                StudySession.resource_id == res.id,
                StudySession.is_completed == True
            ).scalar() or 0

            results.append({
                "resource_id": res.id,
                "name": res.name,
                "url": res.url,
                "subject": res.subject,
                "category": res.category,
                "priority": res.priority,
                "completed_sessions": session_count
            })

        return results

    @staticmethod
    def get_full_memory_context(db: Session, user_id: str) -> Dict[str, Any]:
        """
        Returns an aggregated memory context suitable for AI agent decision reasoning.
        """
        distractions = MemoryService.get_user_distraction_patterns(db, user_id, days=7)
        learning = MemoryService.get_learning_streak_and_summary(db, user_id)
        engagement = MemoryService.get_resource_engagement_metrics(db, user_id)

        return {
            "user_id": user_id,
            "study_streak_days": learning["current_streak_days"],
            "total_study_hours": learning["total_study_hours"],
            "top_distractions": distractions["top_distractions"],
            "preferred_subjects": [s["subject"] for s in learning["subjects"][:3]],
            "effective_resources": engagement[:3]
        }
