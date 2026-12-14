import pytest
import time
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.main import app
from app.database.session import SessionLocal
from app.models import (
    User, Role, UserRole, Device, PairingCode, RefreshToken,
    StudyResource, StudySchedule, StudySession, ApplicationCatalog,
    AppClassification, UsageRecord, AgentDecision, AgentAction
)
from app.authentication.hasher import hash_password, verify_password
from app.authentication.token_service import create_access_token, decode_token
from app.scheduling.scheduler_service import daily_midnight_maintenance

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture(scope="module")
def p12_setup():
    db: Session = SessionLocal()
    # Clean previous test users
    db.query(User).filter(User.username.in_(["p12_tester", "p12_attacker"])).delete(synchronize_session=False)
    db.commit()

    # Create test owner
    owner_role = db.query(Role).filter(Role.name == "OWNER").first()
    owner = User(
        email="p12_tester@focusagent.com",
        username="p12_tester",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=True
    )
    db.add(owner)
    db.flush()
    db.add(UserRole(user_id=owner.id, role_id=owner_role.id))
    db.commit()

    owner_id = owner.id
    db.close()

    yield {"owner_id": owner_id, "username": "p12_tester", "email": "p12_tester@focusagent.com"}

    # Teardown
    clean_db = SessionLocal()
    clean_db.query(User).filter(User.username.in_(["p12_tester", "p12_attacker"])).delete(synchronize_session=False)
    clean_db.commit()
    clean_db.close()

# =============================================================================
# SCENARIO 1: COMPLETE USER ONBOARDING & CONFIGURATION
# =============================================================================
def test_scenario_1_onboarding_and_configuration(client, p12_setup):
    """Scenario 1: User logs in, configures schedules, apps, and study resources."""
    # 1. Login
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Add study resource
    res_resp = client.post("/study/resources", json={
        "name": "Coursera Machine Learning",
        "url": "https://coursera.org/learn/machine-learning",
        "category": "Course",
        "subject": "AI",
        "priority": 5,
        "is_enabled": True
    }, headers=headers)
    assert res_resp.status_code == 201

    # 3. Add study schedule
    sched_resp = client.post("/study/schedules", json={
        "subject": "AI Deep Work",
        "start_time": "14:00",
        "end_time": "17:00",
        "break_interval_minutes": 15,
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri"],
        "is_active": True
    }, headers=headers)
    assert sched_resp.status_code == 201

    # 4. Classify application
    app_resp = client.put("/applications/com.tiktok.android", json={
        "classification": "DISTRACTING",
        "daily_limit_minutes": 20,
        "is_monitored": True
    }, headers=headers)
    assert app_resp.status_code == 200
    assert app_resp.json()["classification"] == "DISTRACTING"

# =============================================================================
# SCENARIO 2: DEVICE PAIRING & TOKEN EXCHANGE
# =============================================================================
def test_scenario_2_device_pairing_and_tokens(client, p12_setup):
    """Scenario 2: Single-use pairing code generation, redemption, and token scoping."""
    # Login as owner
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Generate pairing code
    pair_resp = client.post("/devices/pair", headers=headers)
    assert pair_resp.status_code == 200
    code = pair_resp.json()["pairing_code"]
    assert len(code) == 6

    # Companion submits pairing code
    reg_resp = client.post("/devices/register", json={
        "pairing_code": code,
        "device_fingerprint": "hw_p12_device_fp_987",
        "device_name": "Galaxy S24 Focus Companion",
        "model": "Galaxy S24",
        "android_version": "Android 15"
    })
    assert reg_resp.status_code == 200
    reg_data = reg_resp.json()
    assert reg_data["success"] is True
    assert "device_token" in reg_data
    assert "device_id" in reg_data

# =============================================================================
# SCENARIO 3: REAL-TIME USAGE ACCUMULATION & LIMIT WARNINGS
# =============================================================================
def test_scenario_3_usage_tracking_accumulation(client, p12_setup):
    """Scenario 3: Companion submits multiple usage batches, verifying accumulation."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    dev_headers = {"Authorization": f"Bearer {dev_token}"}
    db.close()

    # Batch 1: 15 minutes of TikTok
    now_iso = datetime.now(timezone.utc).isoformat()
    resp1 = client.post("/usage/report", json={
        "events": [{
            "package_name": "com.tiktok.android",
            "app_name": "TikTok",
            "duration_seconds": 900,
            "session_count": 2,
            "timestamp": now_iso
        }]
    }, headers=dev_headers)
    assert resp1.status_code == 200

    # Batch 2: 15 more minutes (total 30 min, exceeding 20 min limit)
    resp2 = client.post("/usage/report", json={
        "events": [{
            "package_name": "com.tiktok.android",
            "app_name": "TikTok",
            "duration_seconds": 900,
            "session_count": 1,
            "timestamp": now_iso
        }]
    }, headers=dev_headers)
    assert resp2.status_code == 200

    # Verify accumulated duration in DB
    db = SessionLocal()
    rec = db.query(UsageRecord).filter(
        UsageRecord.device_id == dev.id,
        UsageRecord.package_name == "com.tiktok.android",
        UsageRecord.usage_date == date.today()
    ).first()
    assert rec is not None
    assert rec.duration_seconds == 1800 # 30 minutes
    db.close()

# =============================================================================
# SCENARIO 4 & 8: DISTRACTION INTERCEPTION & AUTONOMOUS POLICY EVALUATION
# =============================================================================
def test_scenario_4_and_8_distraction_interception(client, p12_setup):
    """Scenario 4 & 8: Autonomous evaluation intercepts threshold violations."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    dev_headers = {"Authorization": f"Bearer {dev_token}"}
    db.close()

    # Query evaluation when TikTok is foregrounded (30m used vs 20m limit)
    eval_resp = client.post("/agent/evaluate", json={
        "device_id": dev.id,
        "package_name": "com.tiktok.android",
        "force_reevaluation": True
    }, headers=dev_headers)
    assert eval_resp.status_code == 200
    data = eval_resp.json()

    assert data["action_taken"] == "INTERRUPT"
    assert "DailyUsageThresholdRule" in data["rule_triggered"]
    assert data["action_generated"] is True
    assert data["action_id"] is not None

# =============================================================================
# SCENARIO 5: LEARNING RESOURCE REDIRECTION & FALLBACK CHAINS
# =============================================================================
def test_scenario_5_learning_redirection_and_fallbacks(client, p12_setup):
    """Scenario 5: Decision engine prioritizes highest-priority enabled learning resource."""
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Retrieve resources
    res_resp = client.get("/study/resources", headers=headers)
    assert res_resp.status_code == 200
    resources = res_resp.json()
    assert len(resources) >= 1
    top_resource = resources[0]
    assert top_resource["priority"] == 5
    assert "coursera.org" in top_resource["url"]

# =============================================================================
# SCENARIO 6: IDEMPOTENT ACTION EXECUTION & ACKNOWLEDGEMENT
# =============================================================================
def test_scenario_6_idempotent_actions(client, p12_setup):
    """Scenario 6: Intervention action command is acknowledged and duplicate safe."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    dev_headers = {"Authorization": f"Bearer {dev_token}"}

    # Find the pending action from Scenario 4
    action = db.query(AgentAction).filter(
        AgentAction.device_id == dev.id,
        AgentAction.status == "PENDING"
    ).first()
    assert action is not None
    action_id = action.id
    db.close()

    # Acknowledge execution
    ack_resp1 = client.post(f"/agent/actions/{action_id}/acknowledge", json={
        "status": "EXECUTED"
    }, headers=dev_headers)
    assert ack_resp1.status_code == 200

    # Repeat acknowledgement (idempotent - should succeed without error)
    ack_resp2 = client.post(f"/agent/actions/{action_id}/acknowledge", json={
        "status": "EXECUTED"
    }, headers=dev_headers)
    assert ack_resp2.status_code == 200

    # Verify status in DB is EXECUTED
    db = SessionLocal()
    act = db.query(AgentAction).filter(AgentAction.id == action_id).first()
    assert act.status == "EXECUTED"
    assert act.executed_at is not None
    db.close()

# =============================================================================
# SCENARIO 7: OFFLINE RESILIENCE & BATCH RECONNECTION SYNC
# =============================================================================
def test_scenario_7_offline_batch_sync(client, p12_setup):
    """Scenario 7: Simulates offline telemetry batch queued and synced on reconnect."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    dev_headers = {"Authorization": f"Bearer {dev_token}"}
    db.close()

    # Ingest 5 queued events from offline periods
    now_iso = datetime.now(timezone.utc).isoformat()
    offline_events = [
        {"package_name": f"com.offline.app{i}", "app_name": f"App {i}", "duration_seconds": 300, "session_count": 1, "timestamp": now_iso}
        for i in range(5)
    ]
    batch_resp = client.post("/usage/report", json={"events": offline_events}, headers=dev_headers)
    assert batch_resp.status_code == 200
    assert batch_resp.json()["success"] is True

# =============================================================================
# SCENARIO 9: COMPREHENSIVE SECURITY & ACCESS CONTROL TEST SUITE
# =============================================================================
def test_security_suite_invalid_credentials(client):
    """Security Check 1: Invalid login password must return 401 Unauthorized."""
    resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "WrongPassword999!"
    })
    assert resp.status_code == 401

def test_security_suite_expired_jwt(client, p12_setup):
    """Security Check 2: Expired JWT access token must return 401."""
    # Create expired token (1 hour in past)
    expired_token = create_access_token(
        {"sub": p12_setup["owner_id"], "role": "OWNER"},
        expires_delta=timedelta(hours=-1)
    )
    resp = client.get("/dashboard", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()

def test_security_suite_refresh_token_family_revocation(client, p12_setup):
    """Security Check 3: Replayed refresh token triggers automatic family revocation."""
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    rf1 = login_resp.json()["refresh_token"]

    # Legitimate rotation: rf1 -> rf2
    rot_resp = client.post("/auth/refresh", json={"refresh_token": rf1})
    assert rot_resp.status_code == 200
    rf2 = rot_resp.json()["refresh_token"]

    # Attacker replays compromised rf1!
    replay_resp = client.post("/auth/refresh", json={"refresh_token": rf1})
    assert replay_resp.status_code == 401
    assert "compromised" in replay_resp.json()["detail"].lower()

    # Legitimate rf2 must now also be revoked due to token family compromise!
    rot_resp2 = client.post("/auth/refresh", json={"refresh_token": rf2})
    assert rot_resp2.status_code == 401

def test_security_suite_revoked_device_rejection(client, p12_setup):
    """Security Check 4: Revoked mobile device tokens are rejected immediately."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    # Revoke device
    dev.is_active = False
    db.commit()
    db.close()

    resp = client.post("/usage/report", json={"events": []}, headers={"Authorization": f"Bearer {dev_token}"})
    assert resp.status_code == 401
    assert "revoked" in resp.json()["detail"].lower()

    # Re-enable device for other tests
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev.is_active = True
    db.commit()
    db.close()

def test_security_suite_unauthenticated_api_protection(client):
    """Security Check 5: Protected API endpoints reject missing Authorization header."""
    assert client.get("/dashboard").status_code == 401
    assert client.get("/study/resources").status_code == 401
    assert client.post("/devices/pair").status_code == 401
    assert client.get("/reports/daily").status_code == 401

def test_security_suite_privilege_escalation_barrier(client, p12_setup):
    """Security Check 6: Device role cannot access owner management endpoints."""
    db = SessionLocal()
    dev = db.query(Device).filter(Device.device_fingerprint == "hw_p12_device_fp_987").first()
    dev_token = create_access_token({
        "sub": p12_setup["owner_id"],
        "token_type": "device",
        "device_id": dev.id,
        "role": "DEVICE"
    })
    dev_headers = {"Authorization": f"Bearer {dev_token}"}
    db.close()

    # Device attempts to create study resource -> 403 Forbidden
    resp = client.post("/study/resources", json={
        "name": "Hacked Resource", "url": "https://hacked.com", "subject": "Hacking"
    }, headers=dev_headers)
    assert resp.status_code == 403

def test_security_suite_pairing_code_replay(client, p12_setup):
    """Security Check 7: Pairing code cannot be reused after initial consumption."""
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    pair_resp = client.post("/devices/pair", headers=headers)
    code = pair_resp.json()["pairing_code"]

    # First consumption
    reg1 = client.post("/devices/register", json={
        "pairing_code": code,
        "device_fingerprint": "hw_fp_unique_replay_test",
        "device_name": "Test Device"
    })
    assert reg1.status_code == 200

    # Replay attempt
    reg2 = client.post("/devices/register", json={
        "pairing_code": code,
        "device_fingerprint": "hw_fp_unique_replay_test_2",
        "device_name": "Attacker Device"
    })
    assert reg2.status_code == 400
    assert "consumed" in reg2.json()["detail"].lower() or "invalid" in reg2.json()["detail"].lower()

def test_security_suite_sql_injection_defense(client):
    """Security Check 8: SQL Injection vectors are safely escaped via SQLAlchemy parameterized queries."""
    injection_strings = [
        "' OR '1'='1",
        "admin' --",
        "'; DROP TABLE users; --",
        "' UNION SELECT * FROM users --"
    ]
    for injection in injection_strings:
        resp = client.post("/auth/login", json={
            "username": injection,
            "password": "random_password"
        })
        assert resp.status_code == 401

# =============================================================================
# SCENARIO 10: REPORTING, ANALYTICS & MIDNIGHT RESET
# =============================================================================
def test_scenario_10_reporting_and_midnight_reset(client, p12_setup):
    """Scenario 10: Daily and weekly reports aggregate telemetry, midnight maintenance cleans state."""
    login_resp = client.post("/auth/login", json={
        "username": "p12_tester",
        "password": "ValidPassword123!"
    })
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Daily report
    daily_resp = client.get("/reports/daily", headers=headers)
    assert daily_resp.status_code == 200
    daily_data = daily_resp.json()
    assert daily_data["distracting_usage_minutes"] >= 30 # From Scenario 3

    # Weekly report
    weekly_resp = client.get("/reports/weekly", headers=headers)
    assert weekly_resp.status_code == 200
    assert len(weekly_resp.json()["days"]) == 7

    # Trigger midnight maintenance and verify database remains clean and intact
    daily_midnight_maintenance()

    # Foreign key check
    db = SessionLocal()
    violations = db.execute(text("PRAGMA foreign_key_check")).fetchall()
    assert len(violations) == 0
    db.close()
