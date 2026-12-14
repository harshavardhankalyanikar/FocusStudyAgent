import pytest
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.main import app
from app.database.session import SessionLocal
from app.models.user import User
from app.models.device import Device
from app.models.token import RefreshToken, PairingCode
from app.models.usage import UsageRecord
from app.models.study import StudySession, StudyResource, StudySchedule
from app.models.agent import AgentDecision, AgentAction
from app.models.rbac import Role, UserRole
from app.models.application import ApplicationCatalog, AppClassification
from app.authentication.hasher import hash_password
from app.authentication.token_service import create_access_token
from app.scheduling.scheduler_service import (
    start_scheduler,
    shutdown_scheduler,
    get_scheduler_status,
    daily_midnight_maintenance,
    trigger_job_now
)

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture(scope="module")
def setup_test_data():
    db: Session = SessionLocal()
    now = datetime.now(timezone.utc)
    today = date.today()

    # Clean existing test artifacts if any
    db.query(User).filter(User.username.in_(["p10_owner", "p10_device_user"])).delete(synchronize_session=False)
    db.commit()

    # 1. Create owner user
    owner_role = db.query(Role).filter(Role.name == "OWNER").first()
    owner = User(
        email="p10_owner@focusagent.com",
        username="p10_owner",
        hashed_password=hash_password("SecurePass123!"),
        is_active=True
    )
    db.add(owner)
    db.flush()

    db.add(UserRole(user_id=owner.id, role_id=owner_role.id))

    # 2. Register Device
    device = Device(
        user_id=owner.id,
        device_name="Pixel 9 Pro Test",
        device_fingerprint="fp_p10_pixel_9",
        model="Pixel 9 Pro",
        android_version="Android 15",
        is_active=True
    )
    db.add(device)
    db.flush()

    # 3. Add catalog application
    app_meta = db.query(ApplicationCatalog).filter(
        ApplicationCatalog.package_name == "com.instagram.android"
    ).first()
    if not app_meta:
        app_meta = ApplicationCatalog(
            package_name="com.instagram.android",
            app_name="Instagram",
            default_category="Social Media"
        )
        db.add(app_meta)

    app_edu = db.query(ApplicationCatalog).filter(
        ApplicationCatalog.package_name == "org.coursera.android"
    ).first()
    if not app_edu:
        app_edu = ApplicationCatalog(
            package_name="org.coursera.android",
            app_name="Coursera",
            default_category="Education"
        )
        db.add(app_edu)
    db.flush()

    # User app classifications
    db.add(AppClassification(
        user_id=owner.id,
        package_name="com.instagram.android",
        classification="DISTRACTING",
        daily_limit_minutes=30
    ))
    db.add(AppClassification(
        user_id=owner.id,
        package_name="org.coursera.android",
        classification="EDUCATIONAL",
        daily_limit_minutes=120
    ))

    # 4. Add Usage Records
    rec_distract = UsageRecord(
        device_id=device.id,
        package_name="com.instagram.android",
        usage_date=today,
        duration_seconds=2700, # 45 minutes
        session_count=4
    )
    rec_edu = UsageRecord(
        device_id=device.id,
        package_name="org.coursera.android",
        usage_date=today,
        duration_seconds=1800, # 30 minutes
        session_count=2
    )
    db.add_all([rec_distract, rec_edu])

    # 5. Add Study Resource & Study Session
    resource = StudyResource(
        user_id=owner.id,
        name="LeetCode Algorithms",
        url="https://leetcode.com/problemset/all/",
        category="Practice",
        subject="Computer Science",
        priority=5,
        is_enabled=True
    )
    db.add(resource)
    db.flush()

    session_start = datetime(today.year, today.month, today.day, 10, 0, 0)
    session1 = StudySession(
        user_id=owner.id,
        device_id=device.id,
        resource_id=resource.id,
        subject="Computer Science",
        start_time=session_start,
        end_time=session_start + timedelta(hours=1),
        duration_minutes=60,
        is_completed=True,
        notes="Solved two array problems"
    )
    db.add(session1)

    # 6. Add Interruption Decision
    decision = AgentDecision(
        user_id=owner.id,
        device_id=device.id,
        package_name="com.instagram.android",
        action="INTERRUPT",
        explanation="Daily limit exceeded during focus period",
        rule_triggered="DailyUsageThresholdRule",
        timestamp=datetime.now(timezone.utc).replace(tzinfo=None)
    )
    db.add(decision)

    # 7. Add Active Study Schedule
    schedule = StudySchedule(
        user_id=owner.id,
        subject="Daily Focus Block",
        start_time="09:00",
        end_time="11:00", # 120 minutes target
        days_of_week="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        is_active=True
    )
    db.add(schedule)

    db.commit()

    tokens = {
        "owner_token": create_access_token({"sub": owner.id, "email": owner.email, "role": "OWNER"}),
        "owner_id": owner.id,
        "device_id": device.id,
        "resource_id": resource.id
    }
    db.close()

    yield tokens

    # Teardown
    db_clean = SessionLocal()
    db_clean.query(User).filter(User.username == "p10_owner").delete(synchronize_session=False)
    db_clean.commit()
    db_clean.close()


def test_scheduler_lifecycle_and_jobs():
    """Verifies that APScheduler initializes, registers scheduled jobs, and triggers maintenance."""
    start_scheduler()
    status = get_scheduler_status()
    assert status["running"] is True
    assert status["jobs_count"] >= 2

    job_ids = [j["id"] for j in status["jobs"]]
    assert "job_daily_midnight_maintenance" in job_ids
    assert "job_periodic_health_check" in job_ids

    # Trigger manual execution
    assert trigger_job_now("job_daily_midnight_maintenance") is True
    assert trigger_job_now("job_periodic_health_check") is True
    assert trigger_job_now("non_existent_job") is False


def test_daily_midnight_maintenance_hygiene(setup_test_data):
    """Verifies that daily maintenance cleans up expired pairing codes, tokens, and orphaned sessions."""
    db: Session = SessionLocal()
    now = datetime.now(timezone.utc)
    owner_id = setup_test_data["owner_id"]

    # Insert an expired pairing code
    expired_code = PairingCode(
        user_id=owner_id,
        code_hash="expired_hash_123456",
        is_consumed=False,
        expires_at=now - timedelta(minutes=10)
    )
    db.add(expired_code)

    # Insert an orphaned study session (> 8 hours old, not completed)
    orphaned_session = StudySession(
        user_id=owner_id,
        subject="Stale Subject",
        start_time=now - timedelta(hours=10),
        is_completed=False
    )
    db.add(orphaned_session)
    db.commit()
    orphaned_id = orphaned_session.id

    # Execute maintenance
    daily_midnight_maintenance()

    # Refresh test session identity map from DB
    db.expire_all()

    # Verify code was purged
    purged_code = db.query(PairingCode).filter(PairingCode.code_hash == "expired_hash_123456").first()
    assert purged_code is None

    # Verify orphaned session was auto-closed
    closed_session = db.query(StudySession).filter(StudySession.id == orphaned_id).first()
    assert closed_session is not None
    assert closed_session.is_completed is True
    assert "Auto-closed" in closed_session.notes
    db.delete(closed_session)
    db.commit()

    db.close()


def test_daily_report_endpoint(client, setup_test_data):
    """Verifies GET /reports/daily returns structured breakdown, accurate minutes, and goal completion."""
    token = setup_test_data["owner_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/reports/daily", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert "date" in data
    assert data["distracting_usage_minutes"] >= 45 # Instagram 45m
    assert data["study_time_minutes"] >= 90        # 60m session + 30m Coursera
    assert data["interruption_count"] >= 1
    assert data["goal_completion_percentage"] >= 75 # 90m / 120m target = 75%

    breakdown = data["applications_breakdown"]
    assert len(breakdown) >= 2
    pkg_names = [b["package_name"] for b in breakdown]
    assert "com.instagram.android" in pkg_names
    assert "org.coursera.android" in pkg_names


def test_weekly_report_endpoint(client, setup_test_data):
    """Verifies GET /reports/weekly aggregates 7-day comparative history and goal rate."""
    token = setup_test_data["owner_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/reports/weekly", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert len(data["days"]) == 7
    assert len(data["study_hours"]) == 7
    assert len(data["distracting_hours"]) == 7
    assert isinstance(data["weekly_goal_completion"], int)
    # Today's value in the last position of the week
    assert data["study_hours"][-1] >= 1.5 # 90m = 1.5h
    assert data["distracting_hours"][-1] >= 0.7 # 45m = 0.8h


def test_learning_progress_endpoint(client, setup_test_data):
    """Verifies GET /reports/learning-progress returns agent cognitive memory & streak data."""
    token = setup_test_data["owner_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/reports/learning-progress", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["study_streak_days"] >= 1
    assert data["total_study_hours"] >= 1.0
    assert len(data["top_distractions"]) >= 1
    assert "Computer Science" in data["preferred_subjects"]


def test_reports_security_and_rbac(client, setup_test_data):
    """Verifies reports endpoints enforce strict authentication and permission controls."""
    # 1. Unauthenticated request rejected
    resp_unauth = client.get("/reports/daily")
    assert resp_unauth.status_code == 401

    # 2. Valid device token without reports:view rejected with 403 Forbidden
    device_token = create_access_token({
        "sub": setup_test_data["owner_id"],
        "token_type": "device",
        "device_id": setup_test_data["device_id"],
        "role": "DEVICE"
    })
    resp_device = client.get("/reports/daily", headers={"Authorization": f"Bearer {device_token}"})
    assert resp_device.status_code == 403
    assert "Insufficient permissions" in resp_device.json()["detail"]

    # 3. Owner can view scheduler info
    owner_token = setup_test_data["owner_token"]
    resp_sched = client.get("/reports/scheduler/status", headers={"Authorization": f"Bearer {owner_token}"})
    assert resp_sched.status_code == 200
    assert resp_sched.json()["running"] is True
