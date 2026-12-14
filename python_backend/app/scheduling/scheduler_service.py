import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import text
from app.database.session import SessionLocal
from app.models.device import Device
from app.models.token import RefreshToken, PairingCode
from app.models.study import StudySession
from app.models.agent import AgentAction

logger = logging.getLogger("FocusStudyAgent.Scheduler")
logging.basicConfig(level=logging.INFO)

_scheduler: Optional[BackgroundScheduler] = None

def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(daemon=True)
    return _scheduler

def daily_midnight_maintenance():
    """
    Scheduled job executing daily at midnight (00:00:00).
    Performs routine database hygiene:
    1. Expires stale unused pairing codes.
    2. Purges revoked or expired refresh tokens.
    3. Auto-closes orphaned study sessions running > 8 hours.
    4. Marks unacknowledged actions older than 24 hours as FAILED.
    """
    logger.info("Executing scheduled daily midnight maintenance job...")
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        # 1. Clean up expired pairing codes
        expired_codes = db.query(PairingCode).filter(
            PairingCode.expires_at < now,
            PairingCode.is_consumed == False
        ).delete(synchronize_session=False)

        # 2. Clean up expired refresh tokens
        expired_tokens = db.query(RefreshToken).filter(
            RefreshToken.expires_at < now
        ).delete(synchronize_session=False)

        # 3. Auto-close orphaned active study sessions (> 8 hours old)
        stale_threshold = now - timedelta(hours=8)
        orphaned_sessions = db.query(StudySession).filter(
            StudySession.is_completed == False,
            StudySession.start_time < stale_threshold
        ).all()
        for session in orphaned_sessions:
            session.is_completed = True
            session.end_time = session.start_time + timedelta(hours=2)
            session.duration_minutes = 120
            session.notes = (session.notes or "") + " [Auto-closed by midnight scheduler]"

        # 4. Mark stale pending agent actions (> 24 hours) as EXPIRED/FAILED
        stale_action_threshold = now - timedelta(hours=24)
        stale_actions = db.query(AgentAction).filter(
            AgentAction.status == "PENDING",
            AgentAction.created_at < stale_action_threshold
        ).all()
        for action in stale_actions:
            action.status = "FAILED"

        db.commit()
        logger.info(
            f"Daily midnight maintenance completed: "
            f"Expired codes purged: {expired_codes}, "
            f"Expired tokens purged: {expired_tokens}, "
            f"Orphaned sessions closed: {len(orphaned_sessions)}, "
            f"Stale actions finalized: {len(stale_actions)}"
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Error in daily midnight maintenance: {e}", exc_info=True)
    finally:
        db.close()

def periodic_sync_and_health_check():
    """
    Scheduled job running every 15 minutes.
    Audits connected mobile companion devices and system integrity.
    """
    logger.debug("Running periodic synchronization & device health check...")
    db = SessionLocal()
    try:
        total_devices = db.query(Device).filter(Device.is_active == True).count()
        pending_actions = db.query(AgentAction).filter(AgentAction.status == "PENDING").count()
        logger.debug(f"Health check: {total_devices} active devices, {pending_actions} pending actions.")
    except Exception as e:
        logger.error(f"Error in periodic health check: {e}")
    finally:
        db.close()

def start_scheduler():
    """
    Initializes and starts the background task scheduler.
    """
    scheduler = get_scheduler()
    if not scheduler.running:
        # Schedule daily midnight maintenance at 00:00:00
        scheduler.add_job(
            daily_midnight_maintenance,
            trigger=CronTrigger(hour=0, minute=0, second=0),
            id="job_daily_midnight_maintenance",
            name="Daily Midnight Maintenance & Cleanup",
            replace_existing=True
        )

        # Schedule periodic 15-minute sync check
        scheduler.add_job(
            periodic_sync_and_health_check,
            trigger=IntervalTrigger(minutes=15),
            id="job_periodic_health_check",
            name="Periodic System & Device Sync Check",
            replace_existing=True
        )

        scheduler.start()
        logger.info("APScheduler started successfully with background jobs registered.")

def shutdown_scheduler():
    """
    Gracefully shuts down the background scheduler.
    """
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("APScheduler shut down gracefully.")
        _scheduler = None

def get_scheduler_status() -> Dict[str, Any]:
    """
    Returns current status and registered jobs of the scheduler.
    """
    scheduler = get_scheduler()
    jobs_info = []
    if scheduler.running:
        for job in scheduler.get_jobs():
            jobs_info.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None
            })

    return {
        "running": scheduler.running,
        "jobs_count": len(jobs_info),
        "jobs": jobs_info
    }

def trigger_job_now(job_id: str) -> bool:
    """
    Executes a scheduled job immediately on demand.
    """
    if job_id == "job_daily_midnight_maintenance":
        daily_midnight_maintenance()
        return True
    elif job_id == "job_periodic_health_check":
        periodic_sync_and_health_check()
        return True
    return False
