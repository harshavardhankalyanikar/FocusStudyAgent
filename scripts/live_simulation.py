import httpx
import json
import sys
from datetime import datetime, timezone

BASE_URL = "http://localhost:3000/api"

def run_simulation():
    print("=" * 70)
    print("FocusStudyAgent - Live Gateway & System Simulation Pipeline")
    print("=" * 70)

    client = httpx.Client(base_url=BASE_URL, timeout=10.0)

    # 1. Register / Login User
    username = "focus_operator"
    email = "operator@focusstudy.com"
    password = "OperatorPass123!"

    print("[1/9] Authenticating operator user through Node.js Gateway...")
    reg_resp = client.post("/auth/register", json={
        "username": username,
        "email": email,
        "password": password,
        "full_name": "Focus Operator"
    })
    if reg_resp.status_code in [201, 200]:
        print("  -> User registered successfully.")
    elif reg_resp.status_code == 400:
        print("  -> User already exists. Proceeding to login.")
    else:
        print(f"  -> Registration response: {reg_resp.status_code} {reg_resp.text}")

    login_resp = client.post("/auth/login", json={
        "username": username,
        "password": password
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens["access_token"]
    auth_headers = {"Authorization": f"Bearer {access_token}"}
    print("  [OK] Operator logged in. JWT Access Token acquired.")

    # 2. Add Educational Resources
    print("[2/9] Configuring prioritized educational study resources...")
    resources = [
        {
            "name": "LeetCode 75 Study Plan",
            "url": "https://leetcode.com/studyplan/leetcode-75/",
            "category": "Problem Solving",
            "subject": "Algorithms",
            "priority": 1,
            "description": "75 Essential coding problems for technical interviews"
        },
        {
            "name": "Coursera Machine Learning Specialization",
            "url": "https://www.coursera.org/specializations/machine-learning-introduction",
            "category": "AI/ML",
            "subject": "Deep Learning",
            "priority": 2,
            "description": "Andrew Ng DeepLearning.AI ML course"
        },
        {
            "name": "NxtWave CCBP 4.0 Academy",
            "url": "https://learning.ccbp.in/",
            "category": "Full Stack",
            "subject": "Python & React",
            "priority": 3,
            "description": "Industry 4.0 software development curriculum"
        },
        {
            "name": "FreeCodeCamp Interactive CS Lessons",
            "url": "https://www.youtube.com/watch?v=rfscVS0vtbw",
            "category": "Computer Science",
            "subject": "Algorithms & Systems",
            "priority": 4,
            "description": "Comprehensive YouTube educational CS series"
        }
    ]

    for r in resources:
        res_post = client.post("/study/resources", json=r, headers=auth_headers)
        if res_post.status_code == 201:
            print(f"  [+] Created resource: {r['name']} (Priority {r['priority']})")
        else:
            print(f"  [*] Resource note: {r['name']} ({res_post.status_code})")

    # 3. Create Daily Study Schedule
    print("[3/9] Establishing daily focus study block...")
    schedule_data = {
        "subject": "System Design & Algorithms",
        "start_time": "09:00",
        "end_time": "12:00",
        "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "break_interval_minutes": 10,
        "is_active": True
    }
    sched_resp = client.post("/study/schedules", json=schedule_data, headers=auth_headers)
    print(f"  [OK] Study schedule created: HTTP {sched_resp.status_code}")

    # 4. Classify Applications
    print("[4/9] Classifying distracting and educational applications...")
    apps = [
        {"package": "com.instagram.android", "class": "DISTRACTING", "limit": 30},
        {"package": "com.zhiliaoapp.musically", "class": "DISTRACTING", "limit": 20},
        {"package": "com.google.android.youtube", "class": "DISTRACTING", "limit": 45},
        {"package": "org.coursera.android", "class": "EDUCATIONAL", "limit": 0},
        {"package": "com.github.android", "class": "EDUCATIONAL", "limit": 0}
    ]
    for app in apps:
        put_resp = client.put(f"/applications/{app['package']}", json={
            "classification": app["class"],
            "daily_limit_minutes": app["limit"],
            "block_during_sessions": True
        }, headers=auth_headers)
        print(f"  [OK] {app['package']} -> {app['class']} (Limit: {app['limit']}m)")

    # 5. Device Pairing & Registration
    print("[5/9] Simulating Android Companion Device pairing...")
    pair_resp = client.post("/devices/pair", headers=auth_headers)
    assert pair_resp.status_code == 200, f"Pairing failed: {pair_resp.text}"
    pairing_code = pair_resp.json()["pairing_code"]
    print(f"  [OK] Generated single-use pairing code: {pairing_code}")

    reg_dev_resp = client.post("/devices/register", json={
        "pairing_code": pairing_code,
        "device_name": "Pixel 8 Pro (Study Companion)",
        "device_fingerprint": "fp_pixel8pro_hw_9876543210",
        "model": "Google Pixel 8 Pro",
        "android_version": "14.0 (API 34)"
    })
    assert reg_dev_resp.status_code == 200, f"Device registration failed: {reg_dev_resp.text}"
    device_data = reg_dev_resp.json()
    device_id = device_data["device_id"]
    device_token = device_data["device_token"]
    device_headers = {"Authorization": f"Bearer {device_token}"}
    print(f"  [OK] Companion device enrolled: ID={device_id}")

    # 6. Mobile Telemetry Ingestion
    print("[6/9] Ingesting mobile telemetry usage report from companion device...")
    now_iso = datetime.now(timezone.utc).isoformat()
    telemetry_payload = {
        "events": [
            {
                "package_name": "com.instagram.android",
                "app_name": "Instagram",
                "duration_seconds": 3000,
                "session_count": 8,
                "timestamp": now_iso
            },
            {
                "package_name": "com.zhiliaoapp.musically",
                "app_name": "TikTok",
                "duration_seconds": 1500,
                "session_count": 5,
                "timestamp": now_iso
            },
            {
                "package_name": "org.coursera.android",
                "app_name": "Coursera",
                "duration_seconds": 5100,
                "session_count": 2,
                "timestamp": now_iso
            },
            {
                "package_name": "com.github.android",
                "app_name": "GitHub",
                "duration_seconds": 2400,
                "session_count": 4,
                "timestamp": now_iso
            }
        ]
    }
    telemetry_resp = client.post("/usage/report", json=telemetry_payload, headers=device_headers)
    print(f"  [OK] Mobile telemetry ingested: HTTP {telemetry_resp.status_code}")

    # 7. Agent Perception-Action Cycle (Evaluation)
    print("[7/9] Triggering AI Agent Perception-Action cycle on 'com.instagram.android'...")
    eval_resp = client.post("/agent/evaluate", json={
        "package_name": "com.instagram.android",
        "device_id": device_id,
        "force_reevaluation": True
    }, headers=device_headers)
    assert eval_resp.status_code == 200, f"Evaluation failed: {eval_resp.text}"
    eval_data = eval_resp.json()
    action = eval_data.get("action")
    reason = eval_data.get("reason")
    rule = eval_data.get("rule_triggered")
    action_id = eval_data.get("action_id")
    redirect = eval_data.get("redirect_url")
    resource_name = eval_data.get("resource_name")

    print(f"  -> Agent Decision: {action}")
    print(f"  -> Rule Triggered: {rule}")
    print(f"  -> Reason: {reason}")
    print(f"  -> Action Generated: {eval_data.get('action_generated')}")
    print(f"  -> Redirection Target: {resource_name} ({redirect})")

    if action_id:
        print("[7b/9] Companion device acknowledging action execution...")
        ack_resp = client.post(f"/agent/actions/{action_id}/acknowledge", json={
            "status": "EXECUTED",
            "client_timestamp": datetime.now(timezone.utc).isoformat()
        }, headers=device_headers)
        print(f"  [OK] Action acknowledged: HTTP {ack_resp.status_code}")

    # 8. Start & Complete Study Session
    print("[8/9] Simulating live interactive focus study session...")
    start_sess_resp = client.post("/study/sessions/start", json={
        "subject": "Algorithm Optimization",
        "notes": "Solving dynamic programming problems on LeetCode"
    }, headers=auth_headers)
    sess_obj = start_sess_resp.json()
    sess_id = sess_obj.get("session_id") or sess_obj.get("id")
    print(f"  [OK] Study session activated: ID={sess_id}")

    end_sess_resp = client.post("/study/sessions/end", json={
        "session_id": sess_id,
        "notes": "Completed LeetCode 75 Dynamic Programming track (Problems 1-3 solved)"
    }, headers=auth_headers)
    print(f"  [OK] Study session completed: HTTP {end_sess_resp.status_code}")

    # 9. Query Analytics & Telemetry for Visualization
    print("[9/9] Gathering full system telemetry and metrics...")
    dash_resp = client.get("/dashboard", headers=auth_headers)
    daily_resp = client.get("/reports/daily", headers=auth_headers)
    weekly_resp = client.get("/reports/weekly", headers=auth_headers)
    learning_resp = client.get("/reports/learning-progress", headers=auth_headers)
    decisions_resp = client.get("/agent/decisions", headers=auth_headers)
    status_resp = client.get("/agent/status", headers=auth_headers)

    telemetry_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dashboard": dash_resp.json() if dash_resp.status_code == 200 else {},
        "daily_report": daily_resp.json() if daily_resp.status_code == 200 else {},
        "weekly_report": weekly_resp.json() if weekly_resp.status_code == 200 else {},
        "learning_progress": learning_resp.json() if learning_resp.status_code == 200 else {},
        "recent_decisions": decisions_resp.json() if decisions_resp.status_code == 200 else [],
        "agent_status": status_resp.json() if status_resp.status_code == 200 else {},
        "last_evaluation": eval_data
    }

    output_path = "C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/scripts/live_telemetry_dump.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(telemetry_data, f, indent=2)

    print("=" * 70)
    print(f"[SUCCESS] Live simulation finished! Telemetry saved to {output_path}")
    print(f"  Total Study Minutes: {telemetry_data['daily_report'].get('study_minutes', 'N/A')}")
    print(f"  Distracting Minutes: {telemetry_data['daily_report'].get('distracting_minutes', 'N/A')}")
    print(f"  Interventions Triggered: {telemetry_data['daily_report'].get('interventions_count', 'N/A')}")
    print(f"  Current Streak: {telemetry_data['learning_progress'].get('current_streak', 'N/A')} days")
    print("=" * 70)

if __name__ == "__main__":
    run_simulation()
