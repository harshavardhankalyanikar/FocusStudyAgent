import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import httpx

GATEWAY_API_BASE = "http://127.0.0.1:3000/api"
OUTPUT_PATH = Path(__file__).resolve().parent / "api_audit_results.json"


def probe(client, results, category, method, path, expected_statuses, headers=None, json_body=None):
    url = f"{GATEWAY_API_BASE}{path}"
    start = time.perf_counter()
    resp = client.request(method, url, headers=headers, json=json_body)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    ok = resp.status_code in expected_statuses
    preview = ""
    try:
        data = resp.json()
        preview = json.dumps(data)[:160]
    except Exception:
        data = None
        preview = (resp.text or "")[:160].replace("\n", " ")

    record = {
        "index": len(results) + 1,
        "category": category,
        "method": method,
        "endpoint": f"/api{path}",
        "status_code": resp.status_code,
        "expected": list(expected_statuses),
        "passed": ok,
        "latency_ms": latency_ms,
        "preview": preview,
    }
    results.append(record)
    tag = "PASS" if ok else "FAIL"
    print(f"  [{tag}] #{record['index']:02d} {method:<6} /api{path:<42} -> {resp.status_code} ({latency_ms}ms)")
    return resp, data


def run_all_api_checks():
    print("=" * 80)
    print("FocusStudyAgent - Live Full-Stack API Verification Sweep (via Express Gateway)")
    print("=" * 80)

    client = httpx.Client(timeout=15.0)
    results = []
    run_id = uuid.uuid4().hex[:8]
    username = f"api_audit_{run_id}"
    email = f"{username}@focusstudy.com"
    password = "AuditPassword123!"
    new_password = "AuditPassword456!"

    # 1. System Health
    probe(client, results, "System", "GET", "/health", {200})

    # 2. Auth lifecycle (Register, Login, Refresh)
    probe(
        client,
        results,
        "Authentication",
        "POST",
        "/auth/register",
        {201},
        json_body={"username": username, "email": email, "password": password},
    )
    _, login_data = probe(
        client,
        results,
        "Authentication",
        "POST",
        "/auth/login",
        {200},
        json_body={"username": username, "password": password},
    )
    access_token = login_data["access_token"]
    refresh_token = login_data["refresh_token"]
    auth_h = {"Authorization": f"Bearer {access_token}"}

    _, refresh_data = probe(
        client,
        results,
        "Authentication",
        "POST",
        "/auth/refresh",
        {200},
        json_body={"refresh_token": refresh_token},
    )
    access_token = refresh_data["access_token"]
    auth_h = {"Authorization": f"Bearer {access_token}"}

    # 3. Dashboard
    probe(client, results, "Dashboard", "GET", "/dashboard", {200}, headers=auth_h)

    # 4. Applications
    probe(client, results, "Applications", "GET", "/applications", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Applications",
        "PUT",
        "/applications/com.instagram.android",
        {200},
        headers=auth_h,
        json_body={"classification": "DISTRACTING", "daily_limit_minutes": 30, "is_monitored": True},
    )

    # 5. Restrictions CRUD
    _, restr_data = probe(
        client,
        results,
        "Restrictions",
        "POST",
        "/restrictions",
        {200},
        headers=auth_h,
        json_body={
            "package_name": "com.instagram.android",
            "threshold_minutes": 25,
            "restriction_type": "INTERRUPT_AND_REDIRECT",
            "is_enabled": True,
        },
    )
    restr_id = restr_data["id"]
    probe(client, results, "Restrictions", "GET", "/restrictions", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Restrictions",
        "PUT",
        f"/restrictions/{restr_id}",
        {200},
        headers=auth_h,
        json_body={"threshold_minutes": 20, "is_enabled": True},
    )
    probe(client, results, "Restrictions", "DELETE", f"/restrictions/{restr_id}", {200}, headers=auth_h)

    # 6. Study Resources CRUD
    _, res_data = probe(
        client,
        results,
        "Study",
        "POST",
        "/study/resources",
        {201},
        headers=auth_h,
        json_body={
            "name": "LeetCode Top Interview 150",
            "url": "https://leetcode.com/studyplan/top-interview-150/",
            "category": "LeetCode",
            "subject": "Algorithms",
            "priority": 5,
            "is_enabled": True,
        },
    )
    res_id = res_data["id"]
    probe(client, results, "Study", "GET", "/study/resources", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Study",
        "PUT",
        f"/study/resources/{res_id}",
        {200},
        headers=auth_h,
        json_body={"priority": 4},
    )

    # 7. Study Schedules CRUD
    _, sch_data = probe(
        client,
        results,
        "Study",
        "POST",
        "/study/schedules",
        {201},
        headers=auth_h,
        json_body={
            "subject": "Algorithms Deep Work",
            "start_time": "09:00",
            "end_time": "12:00",
            "break_interval_minutes": 10,
            "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "is_active": True,
        },
    )
    sch_id = sch_data["id"]
    probe(client, results, "Study", "GET", "/study/schedules", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Study",
        "PUT",
        f"/study/schedules/{sch_id}",
        {200},
        headers=auth_h,
        json_body={"break_interval_minutes": 15},
    )

    # 8. Study Sessions lifecycle
    _, sess_data = probe(
        client,
        results,
        "Study",
        "POST",
        "/study/sessions/start",
        {200},
        headers=auth_h,
        json_body={"subject": "Algorithms", "resource_id": res_id},
    )
    session_id = sess_data["session_id"]

    # 9. Devices & Pairing
    _, pair_data = probe(client, results, "Devices", "POST", "/devices/pair", {200}, headers=auth_h, json_body={})
    pairing_code = pair_data["pairing_code"]

    _, dev_reg_data = probe(
        client,
        results,
        "Devices",
        "POST",
        "/devices/register",
        {200},
        json_body={
            "pairing_code": pairing_code,
            "device_name": "Audit Pixel 8 Pro",
            "device_fingerprint": f"fp_audit_{run_id}",
            "model": "Pixel 8 Pro",
            "android_version": "14",
        },
    )
    device_id = dev_reg_data["device_id"]
    device_h = {"Authorization": f"Bearer {dev_reg_data['device_token']}"}
    probe(client, results, "Devices", "GET", "/devices", {200}, headers=auth_h)

    # 10. Usage Telemetry
    now_iso = datetime.now(timezone.utc).isoformat()
    probe(
        client,
        results,
        "Usage",
        "POST",
        "/usage/report",
        {200},
        headers=device_h,
        json_body={
            "events": [
                {
                    "package_name": "com.instagram.android",
                    "app_name": "Instagram",
                    "duration_seconds": 2400,
                    "session_count": 6,
                    "timestamp": now_iso,
                }
            ]
        },
    )
    probe(client, results, "Usage", "GET", "/usage/daily", {200}, headers=auth_h)

    # 11. AI Agent Telemetry, Evaluation & Action Acknowledgement
    probe(client, results, "AI Agent", "GET", "/agent/status", {200}, headers=auth_h)
    probe(
        client,
        results,
        "AI Agent",
        "POST",
        "/agent/control",
        {200},
        headers=auth_h,
        json_body={"action": "START"},
    )
    _, eval_data = probe(
        client,
        results,
        "AI Agent",
        "POST",
        "/agent/evaluate",
        {200},
        headers=device_h,
        json_body={"package_name": "com.instagram.android", "force_reevaluation": True},
    )
    probe(client, results, "AI Agent", "GET", "/agent/decisions?limit=10", {200}, headers=auth_h)

    action_id = eval_data.get("action_id")
    probe(
        client,
        results,
        "AI Agent",
        "POST",
        f"/agent/actions/{action_id}/acknowledge",
        {200},
        headers=device_h,
        json_body={"status": "EXECUTED", "executed_at": now_iso},
    )

    # End study session & clean up temporary schedule/resource
    probe(
        client,
        results,
        "Study",
        "POST",
        "/study/sessions/end",
        {200},
        headers=auth_h,
        json_body={"session_id": session_id, "notes": "Completed live API audit session"},
    )
    probe(client, results, "Study", "DELETE", f"/study/schedules/{sch_id}", {200}, headers=auth_h)
    probe(client, results, "Study", "DELETE", f"/study/resources/{res_id}", {200}, headers=auth_h)

    # 12. Reports, Scheduler & Looker BI
    probe(client, results, "Reports & Looker", "GET", "/reports/daily", {200}, headers=auth_h)
    probe(client, results, "Reports & Looker", "GET", "/reports/weekly", {200}, headers=auth_h)
    probe(client, results, "Reports & Looker", "GET", "/reports/learning-progress", {200}, headers=auth_h)
    _, sched_status = probe(
        client, results, "Reports & Looker", "GET", "/reports/scheduler/status", {200}, headers=auth_h
    )
    jobs = sched_status.get("jobs", []) if sched_status else []
    job_id = jobs[0]["id"] if jobs else "daily_midnight_maintenance"
    probe(
        client,
        results,
        "Reports & Looker",
        "POST",
        f"/reports/scheduler/trigger/{job_id}",
        {200},
        headers=auth_h,
        json_body={},
    )
    probe(
        client,
        results,
        "Reports & Looker",
        "GET",
        "/reports/looker/summary?explore=usage_records&days=30",
        {200},
        headers=auth_h,
    )
    probe(
        client,
        results,
        "Reports & Looker",
        "GET",
        "/reports/looker/export?explore=usage_records&format=csv&days=30",
        {200},
        headers=auth_h,
    )
    probe(client, results, "Reports & Looker", "GET", "/reports/looker/lookml", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Reports & Looker",
        "PUT",
        "/reports/looker/config",
        {200},
        headers=auth_h,
        json_body={"instance_url": "https://focusstudy.looker.com", "embed_url": None},
    )
    probe(client, results, "Reports & Looker", "GET", "/reports/looker/config", {200}, headers=auth_h)

    # 13. Device Revocation & Auth Password/Logout cleanup
    probe(client, results, "Devices", "DELETE", f"/devices/{device_id}", {200}, headers=auth_h)
    probe(
        client,
        results,
        "Authentication",
        "POST",
        "/auth/change-password",
        {200},
        headers=auth_h,
        json_body={"old_password": password, "new_password": new_password},
    )
    _, re_login = probe(
        client,
        results,
        "Authentication",
        "POST",
        "/auth/login",
        {200},
        json_body={"username": username, "password": new_password},
    )
    re_auth_h = {"Authorization": f"Bearer {re_login['access_token']}"}
    probe(client, results, "Authentication", "POST", "/auth/logout", {200}, headers=re_auth_h, json_body={})

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    failed = total - passed
    avg_latency = round(sum(r["latency_ms"] for r in results) / total, 2) if total else 0.0
    max_latency = max((r["latency_ms"] for r in results), default=0.0)

    summary = {
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "gateway_base": GATEWAY_API_BASE,
        "total_endpoints_checked": total,
        "passed": passed,
        "failed": failed,
        "pass_rate_pct": round((passed * 100.0) / total, 1) if total else 0.0,
        "avg_latency_ms": avg_latency,
        "max_latency_ms": max_latency,
        "results": results,
    }
    OUTPUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=" * 80)
    print(f"API AUDIT SUMMARY: {passed}/{total} PASSED ({summary['pass_rate_pct']}%) | Avg Latency: {avg_latency}ms | Max: {max_latency}ms")
    print(f"Saved detailed JSON results to: {OUTPUT_PATH}")
    print("=" * 80)
    if failed > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    run_all_api_checks()
