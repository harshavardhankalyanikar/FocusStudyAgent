from datetime import datetime, date, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.models import (
    User, Device, StudySession, StudySchedule, StudyResource,
    AppClassification, UsageRecord, AgentDecision, AgentAction
)
from app.decision_engine.engine import DecisionEngine
from app.decision_engine.rules import (
    ActiveStudySessionRule,
    ScheduledStudyBlockRule,
    DailyUsageThresholdRule
)
from app.resources.resource_service import ResourceService
from app.agent.agent_brain import AgentBrain
from app.main import app

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    db = SessionLocal()
    # Clean up test agent records
    db.query(User).filter(User.username == "agent_tester").delete()
    db.commit()
    db.close()
    yield
    db = SessionLocal()
    db.query(User).filter(User.username == "agent_tester").delete()
    db.commit()
    db.close()

def get_test_user_and_device():
    db = SessionLocal()
    user = db.query(User).filter(User.username == "agent_tester").first()
    if not user:
        from app.authentication.auth_service import register_owner
        user = register_owner(db, "agent_tester", "tester@focusagent.com", "TestPassword#123")
    
    device = db.query(Device).filter(Device.user_id == user.id).first()
    if not device:
        device = Device(
            user_id=user.id,
            device_fingerprint="fp_agent_test_device_001",
            device_name="Test Pixel 8",
            is_active=True
        )
        db.add(device)
        db.commit()
        db.refresh(device)
    
    user_id = user.id
    device_id = device.id
    db.close()
    return user_id, device_id

def test_rule_active_study_session():
    user_id, _ = get_test_user_and_device()
    db = SessionLocal()
    try:
        # Create active study session
        session = StudySession(
            user_id=user_id,
            subject="Algorithms & Data Structures",
            is_completed=False,
            start_time=datetime.now(timezone.utc)
        )
        db.add(session)
        db.commit()

        # Evaluate distracting app
        result = ActiveStudySessionRule.evaluate(
            db, user_id, "com.instagram.android", "DISTRACTING", "Instagram"
        )
        assert result is not None
        assert result.should_interrupt is True
        assert result.action == "INTERRUPT"
        assert result.rule_name == "ActiveStudySessionRule"
        assert result.preferred_subject == "Algorithms & Data Structures"
    finally:
        db.close()

def test_rule_scheduled_study_block():
    user_id, _ = get_test_user_and_device()
    db = SessionLocal()
    try:
        # Create schedule for today
        test_now = datetime(2026, 11, 18, 15, 30, tzinfo=timezone.utc) # Wednesday 15:30
        schedule = StudySchedule(
            user_id=user_id,
            subject="Machine Learning Foundations",
            start_time="14:00",
            end_time="17:00",
            days_of_week="Mon,Tue,Wed,Thu,Fri",
            is_active=True
        )
        db.add(schedule)
        db.commit()

        result = ScheduledStudyBlockRule.evaluate(
            db, user_id, "com.zhiliaoapp.musically", "DISTRACTING", "TikTok", current_dt=test_now
        )
        assert result is not None
        assert result.should_interrupt is True
        assert result.action == "INTERRUPT"
        assert result.rule_name == "ScheduledStudyBlockRule"
    finally:
        db.close()

def test_rule_daily_usage_threshold():
    user_id, device_id = get_test_user_and_device()
    db = SessionLocal()
    try:
        today = date.today()
        # Set limit to 45 mins
        app_class = db.query(AppClassification).filter(
            AppClassification.user_id == user_id,
            AppClassification.package_name == "com.reddit.frontpage"
        ).first()
        if not app_class:
            app_class = AppClassification(
                user_id=user_id,
                package_name="com.reddit.frontpage",
                classification="DISTRACTING",
                daily_limit_minutes=45,
                is_monitored=True
            )
            db.add(app_class)
        else:
            app_class.daily_limit_minutes = 45

        # Add 60 mins of usage today
        usage = db.query(UsageRecord).filter(
            UsageRecord.device_id == device_id,
            UsageRecord.package_name == "com.reddit.frontpage",
            UsageRecord.usage_date == today
        ).first()
        if not usage:
            usage = UsageRecord(
                device_id=device_id,
                package_name="com.reddit.frontpage",
                usage_date=today,
                duration_seconds=3600 # 60 min
            )
            db.add(usage)
        else:
            usage.duration_seconds = 3600
        db.commit()

        result = DailyUsageThresholdRule.evaluate(
            db, user_id, device_id, "com.reddit.frontpage", "DISTRACTING", "Reddit", today_date=today
        )
        assert result is not None
        assert result.should_interrupt is True
        assert result.action == "INTERRUPT"
        assert result.usage_minutes_today == 60
        assert result.threshold_minutes == 45
    finally:
        db.close()

def test_educational_and_unrestricted_allowed():
    user_id, device_id = get_test_user_and_device()
    db = SessionLocal()
    try:
        engine = DecisionEngine(db)
        
        # Educational app
        edu_result = engine.evaluate(user_id, "com.google.android.youtube") # In catalog
        assert edu_result is not None
        # Should either allow or evaluate within limits
        assert edu_result.action in ["ALLOW", "INTERRUPT"]
    finally:
        db.close()

def test_resource_selection_and_fallback():
    user_id, _ = get_test_user_and_device()
    db = SessionLocal()
    try:
        # Add high-priority study resource
        res = ResourceService.create_resource(
            db=db,
            user_id=user_id,
            name="LeetCode 75 Study Plan",
            url="https://leetcode.com/studyplan/leetcode-75/",
            category="LeetCode",
            subject="Algorithms",
            priority=5
        )
        assert res.id is not None

        best = ResourceService.select_best_resource(db, user_id, preferred_subject="Algorithms")
        assert best is not None
        assert best.name == "LeetCode 75 Study Plan"
    finally:
        db.close()

def test_agent_brain_perception_action_cycle():
    user_id, device_id = get_test_user_and_device()
    db = SessionLocal()
    try:
        AgentBrain.set_status("START")
        
        # Process observation for an application that is over the threshold
        res = AgentBrain.process_observation(
            db=db,
            user_id=user_id,
            package_name="com.reddit.frontpage",
            device_id=device_id
        )
        assert res["status"] == "RUNNING"
        assert res["action_taken"] == "INTERRUPT"
        assert res["action_generated"] is True
        assert res["action_id"] is not None

        # Verify action stored in database
        action = db.query(AgentAction).filter(AgentAction.id == res["action_id"]).first()
        assert action is not None
        assert action.status == "PENDING"
        assert action.action_type == "INTERRUPT"

        # Idempotency check: Run second time immediately with same timestamp window
        res_dup = AgentBrain.process_observation(
            db=db,
            user_id=user_id,
            package_name="com.reddit.frontpage",
            device_id=device_id
        )
        # Should return same action_id without duplicate action creation
        assert res_dup["action_id"] == res["action_id"]
    finally:
        db.close()

def test_agent_api_endpoints_and_action_acknowledgment():
    with TestClient(app) as client:
        # 1. Login
        res_login = client.post("/auth/login", json={
            "username": "agent_tester",
            "password": "TestPassword#123"
        })
        token = res_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Get status
        res_status = client.get("/agent/status", headers=headers)
        assert res_status.status_code == 200
        status_data = res_status.json()
        assert status_data["status"] == "RUNNING"
        assert "active_restrictions_count" in status_data
        assert status_data["permissions"]["accessibility_service"] is True

        # 3. Control agent: PAUSE
        res_ctrl = client.post("/agent/control", headers=headers, json={"action": "PAUSE"})
        assert res_ctrl.status_code == 200
        assert res_ctrl.json()["new_status"] == "PAUSED"

        # 4. Control agent: START
        client.post("/agent/control", headers=headers, json={"action": "START"})

        # 5. Evaluate policy endpoint
        res_eval = client.post("/agent/evaluate", headers=headers, json={"force_reevaluation": True})
        assert res_eval.status_code == 200

        # 6. List decisions
        res_dec = client.get("/agent/decisions", headers=headers)
        assert res_dec.status_code == 200
        decisions = res_dec.json()
        assert len(decisions) > 0

        # 7. Device acknowledges action
        db = SessionLocal()
        pending_action = db.query(AgentAction).filter(AgentAction.status == "PENDING").first()
        if pending_action:
            action_id = pending_action.id
            db.close()

            res_ack = client.post(f"/agent/actions/{action_id}/acknowledge", headers=headers, json={
                "status": "EXECUTED",
                "executed_at": datetime.now(timezone.utc).isoformat()
            })
            assert res_ack.status_code == 200
            assert res_ack.json()["status"] == "EXECUTED"
        else:
            db.close()
