from datetime import date, datetime, timezone
from typing import List, Dict, Any, Optional
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.models import (
    UsageRecord,
    ApplicationCatalog,
    AppClassification,
    Device,
    User
)
from app.schemas.usage import UsageReportItem, DailyUsageSummary, AppUsageSummary
from app.agent.agent_brain import AgentBrain
from app.config.settings import settings


def _event_usage_date(event: UsageReportItem) -> date:
    if event.usage_date:
        return event.usage_date

    local_tz = ZoneInfo(settings.DEFAULT_TIMEZONE)
    timestamp = event.timestamp
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(local_tz).date()


def _application_today() -> date:
    return datetime.now(ZoneInfo(settings.DEFAULT_TIMEZONE)).date()

class UsageMonitoringService:
    @staticmethod
    def ingest_events(
        db: Session,
        device_id: str,
        events: List[UsageReportItem]
    ) -> Dict[str, Any]:
        """
        Ingests a batch of usage events reported by a companion Android device.
        Updates daily cumulative duration in usage_records, creates catalog/classification
        entries if new, and triggers immediate policy evaluation for active distracting apps.
        """
        device = db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise ValueError(f"Device with ID '{device_id}' not found.")

        # Update device last seen
        device.last_seen_at = datetime.now(timezone.utc)
        user_id = device.user_id

        interventions = []

        reported_packages_by_date = {}
        for event in events:
            reported_packages_by_date.setdefault(_event_usage_date(event), set()).add(event.package_name)

        # The Android report is a snapshot of the current day's UsageStats.
        # Remove packages that are no longer present so stale/zero-usage records
        # do not remain in today's dashboard.
        for report_date, packages in reported_packages_by_date.items():
            stale_records = db.query(UsageRecord).filter(
                UsageRecord.device_id == device_id,
                UsageRecord.usage_date == report_date
            ).all()
            for record in stale_records:
                if record.package_name not in packages:
                    db.delete(record)
        db.commit()

        for event in events:
            pkg = event.package_name
            event_date = _event_usage_date(event)

            # 1. Ensure package exists in catalog
            catalog_entry = db.query(ApplicationCatalog).filter(
                ApplicationCatalog.package_name == pkg
            ).first()
            if not catalog_entry:
                catalog_entry = ApplicationCatalog(
                    package_name=pkg,
                    app_name=event.app_name or pkg.split(".")[-1].capitalize(),
                    default_category="General"
                )
                db.add(catalog_entry)
                db.flush()

            # 2. Ensure classification exists for this user
            user_class = db.query(AppClassification).filter(
                AppClassification.user_id == user_id,
                AppClassification.package_name == pkg
            ).first()
            if not user_class:
                user_class = AppClassification(
                    user_id=user_id,
                    package_name=pkg,
                    classification="DISTRACTING",
                    daily_limit_minutes=60,
                    is_monitored=True
                )
                db.add(user_class)
                db.flush()

            # 3. Aggregate into usage_records
            usage_record = db.query(UsageRecord).filter(
                UsageRecord.device_id == device_id,
                UsageRecord.package_name == pkg,
                UsageRecord.usage_date == event_date
            ).first()

            if not usage_record:
                usage_record = UsageRecord(
                    device_id=device_id,
                    package_name=pkg,
                    usage_date=event_date,
                    duration_seconds=event.duration_seconds,
                    session_count=event.session_count,
                    last_event_timestamp=event.timestamp
                )
                db.add(usage_record)
            else:
                # Android UsageStats reports are cumulative totals for the day.
                # Replace the snapshot instead of accumulating every sync.
                usage_record.duration_seconds = event.duration_seconds
                usage_record.session_count = event.session_count
                usage_record.last_event_timestamp = event.timestamp

            db.commit()

            # 4. Immediate policy evaluation if the app is currently active
            eval_result = AgentBrain.process_observation(
                db=db,
                user_id=user_id,
                package_name=pkg,
                device_id=device_id
            )
            if eval_result.get("action_taken") == "INTERRUPT":
                interventions.append(eval_result)

        return {
            "success": True,
            "ingested_count": len(events),
            "interventions": interventions
        }

    @staticmethod
    def get_daily_usage_summary(
        db: Session,
        user_id: str,
        target_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """Calculates aggregated daily mobile usage across all paired devices for a user."""
        t_date = target_date or _application_today()

        # Get all devices owned by user
        devices = db.query(Device).filter(Device.user_id == user_id).all()
        device_ids = [d.id for d in devices]

        if not device_ids:
            return {
                "date": t_date,
                "total_usage_minutes": 0,
                "distracting_minutes": 0,
                "educational_minutes": 0,
                "unrestricted_minutes": 0,
                "applications": []
            }

        records = db.query(
            UsageRecord.package_name,
            func.sum(UsageRecord.duration_seconds).label("total_seconds")
        ).filter(
            UsageRecord.device_id.in_(device_ids),
            UsageRecord.usage_date == t_date
        ).group_by(UsageRecord.package_name).all()

        total_secs = 0
        distracting_secs = 0
        educational_secs = 0
        unrestricted_secs = 0
        apps_list = []

        for pkg, secs in records:
            total_secs += secs
            app_class = db.query(AppClassification).filter(
                AppClassification.user_id == user_id,
                AppClassification.package_name == pkg
            ).first()

            catalog = db.query(ApplicationCatalog).filter(
                ApplicationCatalog.package_name == pkg
            ).first()

            classification = app_class.classification if app_class else "DISTRACTING"
            limit = app_class.daily_limit_minutes if app_class else 60
            app_name = catalog.app_name if catalog else pkg.split(".")[-1].capitalize()

            if classification == "DISTRACTING":
                distracting_secs += secs
            elif classification == "EDUCATIONAL":
                educational_secs += secs
            else:
                unrestricted_secs += secs

            apps_list.append({
                "package_name": pkg,
                "name": app_name,
                "classification": classification,
                "usage_minutes": int(secs // 60),
                "daily_limit_minutes": limit
            })

        # Sort applications by usage descending
        apps_list.sort(key=lambda a: a["usage_minutes"], reverse=True)

        return {
            "date": t_date,
            "total_usage_minutes": int(total_secs // 60),
            "distracting_minutes": int(distracting_secs // 60),
            "educational_minutes": int(educational_secs // 60),
            "unrestricted_minutes": int(unrestricted_secs // 60),
            "applications": apps_list
        }
