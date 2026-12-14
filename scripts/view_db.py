import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "python_backend", "focus_study_agent.db")

def inspect_db():
    print("=" * 75)
    print(f"FocusStudyAgent Database Inspector: {os.path.abspath(DB_PATH)}")
    print("=" * 75)

    if not os.path.exists(DB_PATH):
        print(f"[!] Database file does not exist at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # 1. Users
    print("\n--- 1. USERS (table: users) ---")
    c.execute("SELECT id, username, email, is_active, created_at FROM users")
    users = c.fetchall()
    for u in users:
        print(f"  User: {u['username']:<15} | Email: {u['email']:<25} | ID: {u['id']}")

    # 2. Devices
    print("\n--- 2. ENROLLED DEVICES (table: devices) ---")
    c.execute("SELECT id, device_name, model, android_version, is_active FROM devices")
    devices = c.fetchall()
    for d in devices:
        print(f"  Device: {d['device_name']:<25} | Model: {d['model']} | OS: {d['android_version']}")

    # 3. Application Classifications
    print("\n--- 3. APPLICATION CLASSIFICATIONS & LIMITS (table: app_classifications) ---")
    c.execute("SELECT package_name, classification, daily_limit_minutes FROM app_classifications")
    apps = c.fetchall()
    for a in apps:
        print(f"  {a['package_name']:<30} | Class: {a['classification']:<12} | Limit: {a['daily_limit_minutes']} mins")

    # 4. Study Resources
    print("\n--- 4. EDUCATIONAL STUDY RESOURCES (table: study_resources) ---")
    c.execute("SELECT name, category, subject, priority, url FROM study_resources ORDER BY priority ASC")
    res = c.fetchall()
    for r in res:
        print(f"  [Priority {r['priority']}] {r['name']:<35} | {r['category']:<15} | URL: {r['url']}")

    # 5. Study Schedules
    print("\n--- 5. STUDY SCHEDULES (table: study_schedules) ---")
    c.execute("SELECT subject, start_time, end_time, days_of_week, is_active FROM study_schedules")
    scheds = c.fetchall()
    for s in scheds:
        print(f"  Subject: {s['subject']:<25} | Time: {s['start_time']} - {s['end_time']} | Days: {s['days_of_week']}")

    # 6. Usage Records (Today's Ingested Telemetry)
    print("\n--- 6. DAILY USAGE TELEMETRY (table: usage_records) ---")
    c.execute("SELECT package_name, usage_date, duration_seconds, session_count FROM usage_records")
    usage = c.fetchall()
    for u in usage:
        mins = u['duration_seconds'] // 60
        print(f"  {u['package_name']:<30} | Date: {u['usage_date']} | Time: {mins:>3} mins ({u['duration_seconds']}s) | Sessions: {u['session_count']}")

    # 7. Agent Decisions & Actions
    print("\n--- 7. AGENT DECISIONS & ACTIONS (table: agent_decisions) ---")
    c.execute("SELECT package_name, action, rule_triggered, explanation, timestamp FROM agent_decisions ORDER BY timestamp DESC LIMIT 5")
    decisions = c.fetchall()
    for d in decisions:
        print(f"  [{d['action']}] {d['package_name']:<25} | Rule: {d['rule_triggered']:<22} | Time: {d['timestamp']}")
        print(f"      Reason: {d['explanation']}")

    conn.close()
    print("\n" + "=" * 75)

if __name__ == "__main__":
    inspect_db()
