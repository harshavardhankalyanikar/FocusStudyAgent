import sys
import subprocess
from pathlib import Path

REQUIRED_FRONTEND_FILES = [
    "frontend/public/index.html",
    "frontend/public/login.html",
    "frontend/css/styles.css",
    "frontend/css/components.css",
    "frontend/assets/chart.umd.min.js",
    "frontend/js/api.js",
    "frontend/js/auth.js",
    "frontend/js/dashboard.js",
    "frontend/js/applications.js",
    "frontend/js/resources.js",
    "frontend/js/schedule.js",
    "frontend/js/agent.js",
    "frontend/js/reports.js",
    "frontend/js/app.js"
]

REQUIRED_DOM_IDS = [
    # Dashboard metrics
    "metric-total-usage",
    "metric-distracting-usage",
    "metric-remaining-limit",
    "metric-study-time",
    "metric-interruptions",
    "active-session-card",
    "upcoming-schedule-preview",
    "recent-decisions-tbody",
    "focus-distribution-chart",
    # Applications
    "applications-tbody",
    # Resources
    "resources-grid-container",
    "modal-add-resource",
    # Schedules
    "schedules-tbody",
    "modal-add-schedule",
    # Agent
    "agent-status-badge",
    "telemetry-current-app",
    "telemetry-active-restrictions",
    "telemetry-last-action",
    "perm-usage-access",
    "perm-accessibility",
    "perm-overlay",
    # Reports
    "report-goal-progress",
    "app-usage-bar-chart",
    "weekly-trends-line-chart",
    # Auth & Pairing
    "modal-auth",
    "modal-pair-device",
    "pairing-code-box"
]

def test_frontend(root_path: Path):
    print("==================================================")
    print("PHASE 2 VERIFICATION: FRONTEND STRUCTURE & SYNTAX")
    print("==================================================")
    passed = 0
    failed = 0

    print("\n1. Checking Required Frontend Files...")
    for rel_file in REQUIRED_FRONTEND_FILES:
        p = root_path / rel_file
        if p.is_file() and p.stat().st_size > 0:
            print(f"  [PASS] Found file: {rel_file} ({p.stat().st_size} bytes)")
            passed += 1
        else:
            print(f"  [FAIL] Missing or empty: {rel_file}")
            failed += 1

    print("\n2. Checking JavaScript Syntax via Node...")
    js_files = [f for f in REQUIRED_FRONTEND_FILES if f.endswith(".js") and "assets" not in f]
    for rel_js in js_files:
        js_path = str(root_path / rel_js)
        try:
            res = subprocess.run(["node", "-c", js_path], capture_output=True, text=True, check=True)
            print(f"  [PASS] Syntax check passed for: {rel_js}")
            passed += 1
        except Exception as e:
            print(f"  [FAIL] Syntax error in {rel_js}: {e}")
            failed += 1

    print("\n3. Checking Required DOM Elements in index.html...")
    index_html = (root_path / "frontend/public/index.html").read_text(encoding="utf-8")
    for dom_id in REQUIRED_DOM_IDS:
        if f'id="{dom_id}"' in index_html:
            print(f"  [PASS] Found DOM element: #{dom_id}")
            passed += 1
        else:
            print(f"  [FAIL] Missing DOM element: #{dom_id}")
            failed += 1

    print("\n4. Checking Chart.js Offline Bundle...")
    chart_p = root_path / "frontend/assets/chart.umd.min.js"
    if chart_p.is_file() and chart_p.stat().st_size > 50000:
        print(f"  [PASS] Chart.js bundle valid ({chart_p.stat().st_size} bytes)")
        passed += 1
    else:
        print(f"  [FAIL] Chart.js bundle invalid")
        failed += 1

    print("\n==================================================")
    print(f"SUMMARY: Passed: {passed}, Failed: {failed}")
    print("==================================================")
    if failed > 0:
        sys.exit(1)
    else:
        print("PHASE 2 VERIFICATION COMPLETE: ALL CHECKS PASSED.")

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    test_frontend(base)
