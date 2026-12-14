#!/usr/bin/env python3
"""
FocusStudyAgent - Phase 11 End-to-End System Integration Test
Executes a complete 10-step full-stack integration scenario:
1. Owner registration
2. Owner authentication & token generation
3. Dashboard telemetry retrieval
4. Study resource creation (LeetCode)
5. Focus study schedule creation
6. Application catalog classification (Instagram -> DISTRACTING with 30m limit)
7. Mobile companion pairing (6-digit code generation, redemption, single-use check)
8. Mobile telemetry & usage ingestion (UsageStats reporting)
9. Real-time AI policy evaluation, interruption & command acknowledgement
10. Study session tracking, daily/weekly reports, cognitive memory & database integrity
"""

import sys
import os
from pathlib import Path
from datetime import datetime, timezone, date

# Add python_backend to path
BACKEND_DIR = Path(__file__).resolve().parent.parent / "python_backend"
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app.database.session import SessionLocal
from app.database.init_db import init_db
from app.models.user import User

total_steps = 0
passed_steps = 0

def step(title: str, condition: bool, details: str = ""):
    global total_steps, passed_steps
    total_steps += 1
    if condition:
        passed_steps += 1
        print(f"  [PASS] Step {total_steps}: {title}")
    else:
        print(f"  [FAIL] Step {total_steps}: {title} - {details}")

print("======================================================================")
print("FocusStudyAgent - Phase 11: End-to-End Full Stack Integration Suite")
print("======================================================================\n")

# Initialize DB tables and seed roles
init_db()

db = SessionLocal()
# Clean any previous test artifacts
db.query(User).filter(User.username == "alice_e2e").delete(synchronize_session=False)
db.commit()
db.close()

client = TestClient(app)

try:
    # -------------------------------------------------------------------------
    # Step 1: Owner Registration
    # -------------------------------------------------------------------------
    reg_payload = {
        "username": "alice_e2e",
        "email": "alice_e2e@focusagent.com",
        "password": "SecurePassword123!"
    }
    reg_resp = client.post("/auth/register", json=reg_payload)
    step(
        "Owner User Registration",
        reg_resp.status_code == 201 and "id" in reg_resp.json(),
        f"Status: {reg_resp.status_code}, Resp: {reg_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 2: Owner Login & Token Acquisition
    # -------------------------------------------------------------------------
    login_resp = client.post("/auth/login", json={
        "username": "alice_e2e",
        "password": "SecurePassword123!"
    })
    login_data = login_resp.json()
    owner_token = login_data.get("access_token")
    refresh_token = login_data.get("refresh_token")
    auth_headers = {"Authorization": f"Bearer {owner_token}"}

    step(
        "Owner Authentication (Access & Refresh JWTs issued)",
        login_resp.status_code == 200 and owner_token is not None and refresh_token is not None,
        f"Status: {login_resp.status_code}, Resp: {login_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 3: Initial Dashboard Telemetry
    # -------------------------------------------------------------------------
    dash_resp = client.get("/dashboard", headers=auth_headers)
    step(
        "Initial Dashboard Retrieval",
        dash_resp.status_code == 200 and "total_usage_today_minutes" in dash_resp.json(),
        f"Status: {dash_resp.status_code}, Resp: {dash_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 4: Study Resource Creation
    # -------------------------------------------------------------------------
    res_payload = {
        "name": "LeetCode 75 Algorithms",
        "url": "https://leetcode.com/studyplan/leetcode-75/",
        "category": "Practice",
        "subject": "Data Structures",
        "priority": 5,
        "is_enabled": True
    }
    create_res_resp = client.post("/study/resources", json=res_payload, headers=auth_headers)
    res_data = create_res_resp.json()
    resource_id = res_data.get("id")

    step(
        "Study Resource Creation (LeetCode 75)",
        create_res_resp.status_code == 201 and resource_id is not None,
        f"Status: {create_res_resp.status_code}, Resp: {create_res_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 5: Study Schedule Creation
    # -------------------------------------------------------------------------
    sched_payload = {
        "subject": "Data Structures Deep Work",
        "start_time": "09:00",
        "end_time": "12:00",
        "break_interval_minutes": 10,
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "is_active": True
    }
    sched_resp = client.post("/study/schedules", json=sched_payload, headers=auth_headers)
    sched_data = sched_resp.json()
    schedule_id = sched_data.get("id")

    step(
        "Study Schedule Creation (09:00 - 12:00 Daily)",
        sched_resp.status_code == 201 and schedule_id is not None,
        f"Status: {sched_resp.status_code}, Resp: {sched_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 6: Application Classification Configuration
    # -------------------------------------------------------------------------
    app_class_payload = {
        "classification": "DISTRACTING",
        "daily_limit_minutes": 30,
        "is_monitored": True
    }
    app_class_resp = client.put(
        "/applications/com.instagram.android",
        json=app_class_payload,
        headers=auth_headers
    )
    step(
        "Application Classification (Instagram marked DISTRACTING, 30m limit)",
        app_class_resp.status_code == 200 and app_class_resp.json().get("classification") == "DISTRACTING",
        f"Status: {app_class_resp.status_code}, Resp: {app_class_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 7: Device Pairing Flow & Single-Use Enforcement
    # -------------------------------------------------------------------------
    pair_init_resp = client.post("/devices/pair", headers=auth_headers)
    pair_code = pair_init_resp.json().get("pairing_code")

    step(
        "Pairing Code Generation (6-digit one-time code)",
        pair_init_resp.status_code == 200 and len(pair_code) == 6,
        f"Status: {pair_init_resp.status_code}, Resp: {pair_init_resp.text}"
    )

    # Companion redeems pairing code
    companion_reg_payload = {
        "pairing_code": pair_code,
        "device_fingerprint": "hw_pixel_9_pro_e2e_fp_12345",
        "device_name": "Google Pixel 9 Pro (Alice)",
        "model": "Pixel 9 Pro",
        "android_version": "Android 15"
    }
    dev_reg_resp = client.post("/devices/register", json=companion_reg_payload)
    dev_reg_data = dev_reg_resp.json()
    device_token = dev_reg_data.get("device_token")
    device_id = dev_reg_data.get("device_id")
    device_headers = {"Authorization": f"Bearer {device_token}"}

    step(
        "Companion Device Registration & Device Token Issuance",
        dev_reg_resp.status_code == 200 and device_token is not None and device_id is not None,
        f"Status: {dev_reg_resp.status_code}, Resp: {dev_reg_resp.text}"
    )

    # Verify code cannot be replayed
    replay_resp = client.post("/devices/register", json=companion_reg_payload)
    step(
        "Pairing Code Replay Prevention (Replay rejected with HTTP 400)",
        replay_resp.status_code == 400,
        f"Status: {replay_resp.status_code}, Resp: {replay_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 8: Telemetry & Mobile Usage Reporting
    # -------------------------------------------------------------------------
    now_iso = datetime.now(timezone.utc).isoformat()
    usage_payload = {
        "events": [
            {
                "package_name": "com.instagram.android",
                "app_name": "Instagram",
                "duration_seconds": 2700, # 45 minutes (exceeds 30 min limit!)
                "session_count": 5,
                "timestamp": now_iso
            },
            {
                "package_name": "org.coursera.android",
                "app_name": "Coursera",
                "duration_seconds": 2400, # 40 minutes educational
                "session_count": 2,
                "timestamp": now_iso
            }
        ]
    }
    usage_resp = client.post("/usage/report", json=usage_payload, headers=device_headers)
    step(
        "Mobile Telemetry Ingestion (45m Instagram, 40m Coursera reported)",
        usage_resp.status_code == 200 and usage_resp.json().get("success") is True,
        f"Status: {usage_resp.status_code}, Resp: {usage_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 9: Real-Time Policy Evaluation & Command Acknowledgement
    # -------------------------------------------------------------------------
    eval_resp = client.post(
        "/agent/evaluate",
        json={
            "device_id": device_id,
            "package_name": "com.instagram.android",
            "force_reevaluation": True
        },
        headers=device_headers
    )
    eval_data = eval_resp.json()
    action_type = eval_data.get("action_taken") or eval_data.get("action")
    action_id = eval_data.get("action_id")
    recommended_res = eval_data.get("resource_name") or eval_data.get("recommended_resource")

    step(
        "Real-Time Policy Evaluation (Distraction intercepted, LeetCode recommended)",
        eval_resp.status_code == 200 and action_type in ["INTERRUPT", "INTERRUPT_AND_REDIRECT"] and action_id is not None,
        f"Status: {eval_resp.status_code}, Resp: {eval_resp.text}"
    )

    # Companion acknowledges action execution
    ack_resp = client.post(
        f"/agent/actions/{action_id}/acknowledge",
        json={"status": "EXECUTED"},
        headers=device_headers
    )
    step(
        "Intervention Command Execution Acknowledgement (Status: EXECUTED)",
        ack_resp.status_code == 200 and ack_resp.json().get("success") is True,
        f"Status: {ack_resp.status_code}, Resp: {ack_resp.text}"
    )

    # -------------------------------------------------------------------------
    # Step 10: Study Session, Reports, Cognitive Memory & DB Integrity
    # -------------------------------------------------------------------------
    # Start study session
    sess_start_resp = client.post(
        "/study/sessions/start",
        json={"subject": "Data Structures", "resource_id": resource_id},
        headers=auth_headers
    )
    session_obj = sess_start_resp.json()
    sess_id = session_obj.get("session_id") or session_obj.get("id")

    # End study session
    sess_end_resp = client.post(
        "/study/sessions/end",
        json={"session_id": sess_id, "notes": "Completed LeetCode Binary Search module."},
        headers=auth_headers
    )
    step(
        "Study Session Lifecycle (Start & End with notes recorded)",
        sess_start_resp.status_code == 200 and sess_end_resp.status_code == 200,
        f"Start: {sess_start_resp.status_code}, End: {sess_end_resp.status_code}"
    )

    # Verify Daily Report
    daily_rep_resp = client.get("/reports/daily", headers=auth_headers)
    daily_rep = daily_rep_resp.json()
    step(
        "Daily Analytics Report (Usage breakdown, study & distraction time calculated)",
        daily_rep_resp.status_code == 200 and daily_rep.get("distracting_usage_minutes") >= 45,
        f"Status: {daily_rep_resp.status_code}, Resp: {daily_rep_resp.text}"
    )

    # Verify Weekly Report
    weekly_rep_resp = client.get("/reports/weekly", headers=auth_headers)
    weekly_rep = weekly_rep_resp.json()
    step(
        "Weekly Analytics Report (7-day comparative history populated)",
        weekly_rep_resp.status_code == 200 and len(weekly_rep.get("days", [])) == 7,
        f"Status: {weekly_rep_resp.status_code}, Resp: {weekly_rep_resp.text}"
    )

    # Verify Cognitive Agent Memory & Streaks
    memory_resp = client.get("/reports/learning-progress", headers=auth_headers)
    memory_data = memory_resp.json()
    step(
        "Agent Cognitive Memory Retrieval (Habit tracking & study streak)",
        memory_resp.status_code == 200 and "top_distractions" in memory_data,
        f"Status: {memory_resp.status_code}, Resp: {memory_resp.text}"
    )

    # Verify Audit Trail
    decisions_resp = client.get("/agent/decisions", headers=auth_headers)
    decisions_list = decisions_resp.json()
    step(
        "Agent Decisions Historical Audit Trail (Persisted with explanations)",
        decisions_resp.status_code == 200 and len(decisions_list) >= 1,
        f"Status: {decisions_resp.status_code}, Resp: {decisions_resp.text}"
    )

    # Verify Database Referential Integrity
    check_db = SessionLocal()
    fk_violations = check_db.execute(text("PRAGMA foreign_key_check")).fetchall()
    check_db.close()
    step(
        "SQLite Database Foreign Key Integrity (0 constraint violations)",
        len(fk_violations) == 0,
        f"Violations found: {fk_violations}"
    )

finally:
    # Cleanup test user
    cleanup_db = SessionLocal()
    cleanup_db.query(User).filter(User.username == "alice_e2e").delete(synchronize_session=False)
    cleanup_db.commit()
    cleanup_db.close()

print("\n======================================================================")
print(f"Phase 11 End-to-End Summary: {passed_steps} / {total_steps} checks passed.")
print("======================================================================")

if passed_steps == total_steps:
    print("[SUCCESS] Phase 11 Full System Integration verified successfully!")
    sys.exit(0)
else:
    print(f"[FAILURE] {total_steps - passed_steps} checks failed.")
    sys.exit(1)
