from datetime import datetime, timezone, date
import pytest
from fastapi.testclient import TestClient

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.models import User, Device
from app.main import app

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    db = SessionLocal()
    db.query(User).filter(User.username == "phase7_user").delete()
    db.commit()
    db.close()
    yield
    db = SessionLocal()
    db.query(User).filter(User.username == "phase7_user").delete()
    db.commit()
    db.close()

def get_auth_client():
    client = TestClient(app)
    # Register and login
    client.post("/auth/register", json={
        "username": "phase7_user",
        "email": "p7@focusagent.com",
        "password": "Password123#Secure"
    })
    res_login = client.post("/auth/login", json={
        "username": "phase7_user",
        "password": "Password123#Secure"
    })
    token = res_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return client, headers

def test_applications_catalog_and_classification_update():
    client, headers = get_auth_client()

    # 1. List applications
    res = client.get("/applications", headers=headers)
    assert res.status_code == 200
    apps = res.json()
    assert len(apps) >= 5
    assert any(a["package_name"] == "com.instagram.android" for a in apps)

    # 2. Update classification and limit
    res_update = client.put("/applications/com.instagram.android", headers=headers, json={
        "classification": "DISTRACTING",
        "daily_limit_minutes": 50,
        "is_monitored": True
    })
    assert res_update.status_code == 200
    data = res_update.json()
    assert data["classification"] == "DISTRACTING"
    assert data["daily_limit_minutes"] == 50

def test_restrictions_crud():
    client, headers = get_auth_client()

    # 1. Create restriction
    res_create = client.post("/restrictions", headers=headers, json={
        "package_name": "com.zhiliaoapp.musically",
        "threshold_minutes": 35,
        "restriction_type": "INTERRUPT_AND_REDIRECT"
    })
    assert res_create.status_code == 200
    restr = res_create.json()
    restr_id = restr["id"]
    assert restr["threshold_minutes"] == 35

    # 2. List restrictions
    res_list = client.get("/restrictions", headers=headers)
    assert res_list.status_code == 200
    assert any(r["id"] == restr_id for r in res_list.json())

    # 3. Update restriction
    res_put = client.put(f"/restrictions/{restr_id}", headers=headers, json={
        "threshold_minutes": 25
    })
    assert res_put.status_code == 200
    assert res_put.json()["threshold_minutes"] == 25

    # 4. Delete restriction
    res_del = client.delete(f"/restrictions/{restr_id}", headers=headers)
    assert res_del.status_code == 200

def test_usage_ingest_and_daily_summary():
    client, headers = get_auth_client()

    # Pair a device first
    res_pair = client.post("/devices/pair", headers=headers)
    code = res_pair.json()["pairing_code"]
    res_reg = client.post("/devices/register", json={
        "pairing_code": code,
        "device_name": "P7 Companion",
        "device_fingerprint": "p7_hw_fingerprint_999"
    })
    dev_token = res_reg.json()["device_token"]
    dev_headers = {"Authorization": f"Bearer {dev_token}"}

    # Submit usage report
    now_iso = datetime.now(timezone.utc).isoformat()
    res_ingest = client.post("/usage/report", headers=dev_headers, json={
        "events": [
            {
                "package_name": "com.instagram.android",
                "app_name": "Instagram",
                "duration_seconds": 1800, # 30 mins
                "session_count": 3,
                "timestamp": now_iso
            },
            {
                "package_name": "com.google.android.youtube",
                "app_name": "YouTube",
                "duration_seconds": 1200, # 20 mins
                "session_count": 2,
                "timestamp": now_iso
            }
        ]
    })
    assert res_ingest.status_code == 200
    assert res_ingest.json()["ingested_count"] == 2

    # Verify daily usage summary
    res_daily = client.get("/usage/daily", headers=headers)
    assert res_daily.status_code == 200
    summary = res_daily.json()
    assert summary["total_usage_minutes"] >= 50
    assert any(a["package_name"] == "com.instagram.android" for a in summary["applications"])

def test_study_resources_crud():
    client, headers = get_auth_client()

    # 1. Create study resource
    res_create = client.post("/study/resources", headers=headers, json={
        "name": "Coursera Deep Learning",
        "url": "https://www.coursera.org/specializations/deep-learning",
        "category": "Coursera",
        "subject": "Deep Learning",
        "priority": 4,
        "is_enabled": True
    })
    assert res_create.status_code == 201
    res_id = res_create.json()["id"]

    # 2. List resources
    res_list = client.get("/study/resources", headers=headers)
    assert res_list.status_code == 200
    assert any(r["id"] == res_id for r in res_list.json())

    # 3. Update resource
    res_update = client.put(f"/study/resources/{res_id}", headers=headers, json={
        "priority": 5
    })
    assert res_update.status_code == 200
    assert res_update.json()["priority"] == 5

    # 4. Delete resource
    res_del = client.delete(f"/study/resources/{res_id}", headers=headers)
    assert res_del.status_code == 200

def test_study_schedules_crud():
    client, headers = get_auth_client()

    # 1. Create schedule
    res_create = client.post("/study/schedules", headers=headers, json={
        "subject": "Morning Coding Focus",
        "start_time": "08:00",
        "end_time": "11:00",
        "break_interval_minutes": 10,
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri"],
        "is_active": True
    })
    assert res_create.status_code == 201
    sch_id = res_create.json()["id"]

    # 2. List schedules
    res_list = client.get("/study/schedules", headers=headers)
    assert res_list.status_code == 200
    assert any(s["id"] == sch_id for s in res_list.json())

    # 3. Update schedule
    res_update = client.put(f"/study/schedules/{sch_id}", headers=headers, json={
        "break_interval_minutes": 15
    })
    assert res_update.status_code == 200
    assert res_update.json()["break_interval_minutes"] == 15

    # 4. Delete schedule
    res_del = client.delete(f"/study/schedules/{sch_id}", headers=headers)
    assert res_del.status_code == 200

def test_study_session_lifecycle():
    client, headers = get_auth_client()

    # 1. Start study session
    res_start = client.post("/study/sessions/start", headers=headers, json={
        "subject": "System Design Architecture"
    })
    assert res_start.status_code == 200
    session_id = res_start.json()["session_id"]
    assert session_id is not None

    # 2. End study session
    res_end = client.post("/study/sessions/end", headers=headers, json={
        "session_id": session_id,
        "notes": "Covered rate limiting and cache stampede strategies"
    })
    assert res_end.status_code == 200
    assert res_end.json()["is_completed"] is True

def test_dashboard_endpoint_real_data():
    client, headers = get_auth_client()

    res = client.get("/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert "total_usage_today_minutes" in data
    assert "distracting_usage_today_minutes" in data
    assert "remaining_limit_minutes" in data
    assert "total_study_time_minutes" in data
    assert "interruption_count" in data
    assert "usage_breakdown" in data
    assert "recent_decisions" in data

def test_usage_ingestion_triggers_immediate_interruption():
    client, headers = get_auth_client()

    # Pair device first
    res_pair = client.post("/devices/pair", headers=headers)
    code = res_pair.json()["pairing_code"]
    res_reg = client.post("/devices/register", json={
        "pairing_code": code,
        "device_name": "P7 Alert Device",
        "device_fingerprint": "p7_hw_alert_fingerprint_777"
    })
    dev_token = res_reg.json()["device_token"]
    dev_headers = {"Authorization": f"Bearer {dev_token}"}

    # Set Instagram limit to 10 mins
    client.put("/applications/com.instagram.android", headers=headers, json={
        "classification": "DISTRACTING",
        "daily_limit_minutes": 10
    })

    # Ingest 25 mins of usage via device token
    res_ingest = client.post("/usage/report", headers=dev_headers, json={
        "events": [
            {
                "package_name": "com.instagram.android",
                "app_name": "Instagram",
                "duration_seconds": 1500, # 25 mins > 10 min limit
                "session_count": 1,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        ]
    })
    assert res_ingest.status_code == 200
    data = res_ingest.json()
    assert len(data["interventions"]) > 0
    intervention = data["interventions"][0]
    assert intervention["action_taken"] == "INTERRUPT"
    assert intervention["action_generated"] is True
