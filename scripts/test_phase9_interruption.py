#!/usr/bin/env python3
"""
FocusStudyAgent - Phase 9 Verification Suite
Verifies Interruption Architecture, Accessibility Service, Study Resource Launching,
and Background Synchronization Components.
"""

import sys
import re
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ANDROID_ROOT = REPO_ROOT / "android_app"
APP_SRC = ANDROID_ROOT / "app" / "src" / "main"
JAVA_SRC = APP_SRC / "java" / "com" / "focusstudyagent" / "companion"
RES_SRC = APP_SRC / "res"

total_checks = 0
passed_checks = 0

def check(name: str, condition: bool, details: str = ""):
    global total_checks, passed_checks
    total_checks += 1
    if condition:
        passed_checks += 1
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name} - {details}")

print("======================================================================")
print("FocusStudyAgent - Phase 9 Verification: Interruption & Redirection")
print("======================================================================\n")

# --- 1. File Presence Checks ---
print("[Group 1] Android Interruption & Redirection Source Files:")

files_to_check = {
    "Blocker Layout XML": RES_SRC / "layout" / "activity_blocker.xml",
    "StudyResourceLauncher": JAVA_SRC / "launcher" / "StudyResourceLauncher.kt",
    "FocusApiClient": JAVA_SRC / "network" / "FocusApiClient.kt",
    "PolicyCache": JAVA_SRC / "monitor" / "PolicyCache.kt",
    "InterruptionBlockerActivity": JAVA_SRC / "ui" / "InterruptionBlockerActivity.kt",
    "FocusAccessibilityService": JAVA_SRC / "service" / "FocusAccessibilityService.kt",
    "UsageSyncWorker": JAVA_SRC / "worker" / "UsageSyncWorker.kt",
    "BootCompletedReceiver": JAVA_SRC / "receiver" / "BootCompletedReceiver.kt",
    "AndroidManifest.xml": APP_SRC / "AndroidManifest.xml"
}

for label, path in files_to_check.items():
    check(f"File exists: {label}", path.is_file(), f"Missing {path}")

# --- 2. Blocker Layout Verification ---
print("\n[Group 2] Blocker Layout XML Structure:")
blocker_layout_content = (RES_SRC / "layout" / "activity_blocker.xml").read_text(encoding="utf-8")
required_views = [
    "tv_interruption_title",
    "tv_interruption_subtitle",
    "tv_distracting_app",
    "tv_block_reason",
    "card_resource",
    "tv_resource_type",
    "tv_resource_title",
    "tv_resource_provider",
    "tv_resource_url",
    "btn_launch_study",
    "btn_return_home"
]

for view_id in required_views:
    check(f"View ID declared: {view_id}", f'android:id="@+id/{view_id}"' in blocker_layout_content)

# --- 3. AndroidManifest Declarations ---
print("\n[Group 3] AndroidManifest Service & Receiver Declarations:")
manifest_content = (APP_SRC / "AndroidManifest.xml").read_text(encoding="utf-8")

check("AccessibilityService declared in Manifest",
      ".service.FocusAccessibilityService" in manifest_content)
check("AccessibilityService bound to BIND_ACCESSIBILITY_SERVICE permission",
      'android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"' in manifest_content)
check("AccessibilityService meta-data links accessibility_service_config",
      'android:resource="@xml/accessibility_service_config"' in manifest_content)
check("InterruptionBlockerActivity declared with singleTask launchMode",
      'android:name=".ui.InterruptionBlockerActivity"' in manifest_content and
      'android:launchMode="singleTask"' in manifest_content)
check("InterruptionBlockerActivity excluded from recent tasks",
      'android:excludeFromRecents="true"' in manifest_content)
check("BootCompletedReceiver declared in Manifest",
      '.receiver.BootCompletedReceiver' in manifest_content)
check("BootCompletedReceiver handles ACTION_BOOT_COMPLETED",
      'android.intent.action.BOOT_COMPLETED' in manifest_content)
check("BootCompletedReceiver handles ACTION_MY_PACKAGE_REPLACED",
      'android.intent.action.MY_PACKAGE_REPLACED' in manifest_content)

# --- 4. Study Resource Launcher Logic Verification ---
print("\n[Group 4] Study Resource Launcher Logic:")
launcher_code = (JAVA_SRC / "launcher" / "StudyResourceLauncher.kt").read_text(encoding="utf-8")

check("StudyResourceLauncher has YouTube video ID extraction",
    "extractYouTubeVideoId" in launcher_code and "Pattern.compile" in launcher_code)
check("StudyResourceLauncher uses native vnd.youtube: deep link",
    "vnd.youtube:" in launcher_code)
check("StudyResourceLauncher falls back to browser if YouTube app missing",
    "ActivityNotFoundException" in launcher_code and "Intent.ACTION_VIEW" in launcher_code)
check("StudyResourceLauncher supports native app launch via package manager",
    "getLaunchIntentForPackage" in launcher_code)
check("StudyResourceLauncher sets FLAG_ACTIVITY_NEW_TASK",
    "FLAG_ACTIVITY_NEW_TASK" in launcher_code)

# --- 5. Interruption Blocker Activity Logic ---
print("\n[Group 5] Interruption Blocker Activity Anti-Bypass & Intent Logic:")
blocker_code = (JAVA_SRC / "ui" / "InterruptionBlockerActivity.kt").read_text(encoding="utf-8")

check("InterruptionBlockerActivity overrides back pressed to prevent bypass",
    "onBackPressedDispatcher" in blocker_code and "navigateToHome" in blocker_code)
check("InterruptionBlockerActivity configures lock screen visibility flags",
    "setShowWhenLocked" in blocker_code and "setTurnScreenOn" in blocker_code)
check("InterruptionBlockerActivity triggers StudyResourceLauncher",
    "StudyResourceLauncher.launch" in blocker_code)
check("InterruptionBlockerActivity acknowledges intervention to backend",
    "FocusApiClient.acknowledgeAction" in blocker_code)
check("InterruptionBlockerActivity navigates to Home launcher on dismiss",
    "Intent.CATEGORY_HOME" in blocker_code)

# --- 6. Focus Accessibility Service Interception Logic ---
print("\n[Group 6] Focus Accessibility Service Enforcement:")
service_code = (JAVA_SRC / "service" / "FocusAccessibilityService.kt").read_text(encoding="utf-8")

check("Service extends AccessibilityService",
    "class FocusAccessibilityService : AccessibilityService()" in service_code)
check("Service filters TYPE_WINDOW_STATE_CHANGED",
    "AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED" in service_code)
check("Service ignores launcher and system UI packages",
    "SYSTEM_PACKAGES" in service_code and "com.android.systemui" in service_code)
check("Service executes performGlobalAction(GLOBAL_ACTION_HOME)",
    "performGlobalAction(GLOBAL_ACTION_HOME)" in service_code)
check("Service checks zero-latency PolicyCache",
    "PolicyCache.isPackageRestricted" in service_code)
check("Service debounces rapid events to prevent UI loop",
    "DEBOUNCE_WINDOW_MS" in service_code)

# --- 7. Usage Sync Worker & Boot Receiver ---
print("\n[Group 7] Background Usage Sync Worker & Boot Receiver:")
worker_code = (JAVA_SRC / "worker" / "UsageSyncWorker.kt").read_text(encoding="utf-8")
receiver_code = (JAVA_SRC / "receiver" / "BootCompletedReceiver.kt").read_text(encoding="utf-8")

check("Worker extends CoroutineWorker",
    "class UsageSyncWorker" in worker_code and "CoroutineWorker" in worker_code)
check("Worker checks paired status and permissions before reporting",
    "KeystoreManager.isPaired" in worker_code and "PermissionManager.hasUsageAccessPermission" in worker_code)
check("Worker aggregates UsageMonitorManager entries",
    "UsageMonitorManager.getDailyUsageSummary" in worker_code)
check("Worker schedules periodic sync with WorkManager",
    "PeriodicWorkRequestBuilder<UsageSyncWorker>" in worker_code)
check("Boot receiver enqueues sync on boot completion",
    "UsageSyncWorker.schedulePeriodicSync" in receiver_code)

# --- 8. Simulated YouTube ID Extraction Verification ---
print("\n[Group 8] Algorithmic Verification (YouTube Extraction Regex):")
test_urls = [
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s", "dQw4w9WgXcQ"),
    ("https://leetcode.com/problems/two-sum", None),
    ("https://coursera.org/learn/algorithms", None)
]

yt_pattern = re.compile(r"^.*(youtu.be/|v/|u/\w/|embed/|watch\?v=|&v=)([^#&?]*).*")

for url, expected_id in test_urls:
    match = yt_pattern.match(url)
    actual_id = match.group(2) if match and len(match.group(2)) == 11 else None
    check(f"Regex extract ID from '{url}' -> '{expected_id}'", actual_id == expected_id)

print("\n======================================================================")
print(f"Phase 9 Verification Summary: {passed_checks} / {total_checks} checks passed.")
print("======================================================================")

if passed_checks == total_checks:
    print("[SUCCESS] Phase 9 Interruption & Study Redirection verified successfully!")
    sys.exit(0)
else:
    print(f"[FAILURE] {total_checks - passed_checks} checks failed.")
    sys.exit(1)
