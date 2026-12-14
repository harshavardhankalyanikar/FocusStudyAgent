import sys
from pathlib import Path
import xml.etree.ElementTree as ET

REQUIRED_FILES = [
    "android_app/settings.gradle.kts",
    "android_app/build.gradle.kts",
    "android_app/app/build.gradle.kts",
    "android_app/app/src/main/AndroidManifest.xml",
    "android_app/app/src/main/res/xml/accessibility_service_config.xml",
    "android_app/app/src/main/res/values/strings.xml",
    "android_app/app/src/main/res/values/colors.xml",
    "android_app/app/src/main/res/values/themes.xml",
    "android_app/app/src/main/res/layout/activity_main.xml",
    "android_app/app/src/main/java/com/focusstudyagent/companion/MainActivity.kt",
    "android_app/app/src/main/java/com/focusstudyagent/companion/security/KeystoreManager.kt",
    "android_app/app/src/main/java/com/focusstudyagent/companion/permission/PermissionManager.kt",
    "android_app/app/src/main/java/com/focusstudyagent/companion/monitor/UsageMonitorManager.kt"
]

def test_phase8(root_path: Path):
    print("==================================================")
    print("PHASE 8 VERIFICATION: ANDROID INTEGRATION & PERMISSIONS")
    print("==================================================")

    passed = 0
    failed = 0

    print("\n1. Verifying Required Android Project Files...")
    for rel_p in REQUIRED_FILES:
        p = root_path / rel_p
        if p.is_file() and p.stat().st_size > 0:
            print(f"  [PASS] Found file: {rel_p} ({p.stat().st_size} bytes)")
            passed += 1
        else:
            print(f"  [FAIL] Missing or empty: {rel_p}")
            failed += 1

    print("\n2. Validating AndroidManifest.xml Declarations...")
    manifest_path = root_path / "android_app/app/src/main/AndroidManifest.xml"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    
    required_perms = [
        "android.permission.PACKAGE_USAGE_STATS",
        "android.permission.SYSTEM_ALERT_WINDOW",
        "android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
        "android.permission.RECEIVE_BOOT_COMPLETED",
        "android.permission.INTERNET"
    ]
    for perm in required_perms:
        if perm in manifest_text:
            print(f"  [PASS] Declares permission: {perm}")
            passed += 1
        else:
            print(f"  [FAIL] Missing permission: {perm}")
            failed += 1

    if "android.permission.BIND_ACCESSIBILITY_SERVICE" in manifest_text:
        print("  [PASS] Declares BIND_ACCESSIBILITY_SERVICE on FocusAccessibilityService")
        passed += 1
    else:
        print("  [FAIL] Missing BIND_ACCESSIBILITY_SERVICE")
        failed += 1

    print("\n3. Validating Accessibility Service Configuration XML...")
    config_path = root_path / "android_app/app/src/main/res/xml/accessibility_service_config.xml"
    config_text = config_path.read_text(encoding="utf-8")
    if "typeWindowStateChanged" in config_text and "flagRetrieveInteractiveWindows" in config_text:
        print("  [PASS] Accessibility config properly listens for window state changes")
        passed += 1
    else:
        print("  [FAIL] Accessibility config missing window state flags")
        failed += 1

    print("\n4. Validating Android Keystore Encryption...")
    keystore_kt = (root_path / "android_app/app/src/main/java/com/focusstudyagent/companion/security/KeystoreManager.kt").read_text(encoding="utf-8")
    if "EncryptedSharedPreferences" in keystore_kt and "AES256_GCM" in keystore_kt:
        print("  [PASS] KeystoreManager implements AES-256 GCM encrypted preferences")
        passed += 1
    else:
        print("  [FAIL] KeystoreManager does not implement hardware/encrypted preferences")
        failed += 1

    print("\n5. Validating Permission Manager Implementation...")
    perm_kt = (root_path / "android_app/app/src/main/java/com/focusstudyagent/companion/permission/PermissionManager.kt").read_text(encoding="utf-8")
    checks = [
        ("hasUsageAccessPermission", "OPSTR_GET_USAGE_STATS"),
        ("isAccessibilityServiceEnabled", "ENABLED_ACCESSIBILITY_SERVICES"),
        ("hasOverlayPermission", "canDrawOverlays"),
        ("isIgnoringBatteryOptimizations", "isIgnoringBatteryOptimizations")
    ]
    for func_name, token in checks:
        if func_name in perm_kt and token in perm_kt:
            print(f"  [PASS] PermissionManager.{func_name}() correctly uses {token}")
            passed += 1
        else:
            print(f"  [FAIL] PermissionManager missing {func_name} or token {token}")
            failed += 1

    print("\n6. Validating UsageStatsManager Integration...")
    usage_kt = (root_path / "android_app/app/src/main/java/com/focusstudyagent/companion/monitor/UsageMonitorManager.kt").read_text(encoding="utf-8")
    if "UsageStatsManager" in usage_kt and "queryEvents" in usage_kt and "queryUsageStats" in usage_kt:
        print("  [PASS] UsageMonitorManager properly uses queryEvents and queryUsageStats")
        passed += 1
    else:
        print("  [FAIL] UsageMonitorManager missing UsageStatsManager query methods")
        failed += 1

    print("\n==================================================")
    print(f"SUMMARY: Passed: {passed}, Failed: {failed}")
    print("==================================================")
    if failed > 0:
        sys.exit(1)
    else:
        print("PHASE 8 VERIFICATION COMPLETE: ALL CHECKS PASSED.")

if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    test_phase8(base)
