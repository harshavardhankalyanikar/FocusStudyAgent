# FocusStudyAgent - Android System Permissions & Enforcement Architecture

## 1. Overview of Android Permissions

FocusStudyAgent uses standard, sanctioned Android OS system APIs to monitor distraction habits and launch educational resources without requiring device rooting or fragile shell commands.

| Permission / Capability | Protection Level | Purpose in FocusStudyAgent |
|---|---|---|
| `android.permission.PACKAGE_USAGE_STATS` | Special Access (AppOps) | Historical and daily app screen time tracking via `UsageStatsManager`. |
| `android.permission.BIND_ACCESSIBILITY_SERVICE` | Signature / System | Real-time foreground application detection and home neutralization. |
| `android.permission.SYSTEM_ALERT_WINDOW` | Special Access | Displaying distraction interruption interfaces over running tasks. |
| `android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` | Normal | Preventing Android Doze mode from halting background sync workers. |
| `android.permission.RECEIVE_BOOT_COMPLETED` | Normal | Enqueuing periodic sync workers immediately upon device restart. |
| `android.permission.FOREGROUND_SERVICE` | Normal | Guaranteeing background execution longevity. |

---

## 2. Permission Details & User Grant Flows

### 2.1 Usage Stats Access (`PACKAGE_USAGE_STATS`)
- **Purpose:** Enables querying `UsageStatsManager.queryUsageStats()` and `queryEvents()` to measure exact foreground durations and session launch counts.
- **Declaration:** Declared in `AndroidManifest.xml` with `tools:ignore="ProtectedPermissions"`.
- **Grant Navigation:** Android does not support runtime dialogs for usage stats. The user must be guided to the system Settings screen:
  ```kotlin
  val intent = Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS).apply {
      flags = Intent.FLAG_ACTIVITY_NEW_TASK
  }
  context.startActivity(intent)
  ```
- **Programmatic Check:**
  ```kotlin
  val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
  val mode = appOps.unsafeCheckOpNoThrow(
      AppOpsManager.OPSTR_GET_USAGE_STATS,
      Process.myUid(),
      context.packageName
  )
  val isGranted = (mode == AppOpsManager.MODE_ALLOWED)
  ```

---

### 2.2 Accessibility Service (`BIND_ACCESSIBILITY_SERVICE`)
- **Purpose:** Acts as the primary real-time enforcement sensor. Receives `TYPE_WINDOW_STATE_CHANGED` events whenever the active window transition occurs.
- **Service Configuration XML (`res/xml/accessibility_service_config.xml`):**
  ```xml
  <accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
      android:accessibilityEventTypes="typeWindowStateChanged"
      android:accessibilityFeedbackType="feedbackGeneric"
      android:accessibilityFlags="flagDefault|flagRetrieveInteractiveWindows|flagIncludeNotImportantViews"
      android:canRetrieveWindowContent="false"
      android:description="@string/accessibility_service_desc"
      android:notificationTimeout="100" />
  ```
- **Privacy Assurance:** `canRetrieveWindowContent` is explicitly set to `false`. The service **never** inspects keystrokes, passwords, or on-screen text; it solely reads the active `packageName`.
- **Enforcement Action:**
  ```kotlin
  // Minimizes the distracting application instantly
  performGlobalAction(GLOBAL_ACTION_HOME)
  ```

---

### 2.3 System Alert Window (`SYSTEM_ALERT_WINDOW`)
- **Purpose:** Allows `InterruptionBlockerActivity` to surface directly in front of the user when an app limit is violated.
- **Grant Navigation:**
  ```kotlin
  val intent = Intent(
      Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
      Uri.parse("package:${context.packageName}")
  ).apply {
      flags = Intent.FLAG_ACTIVITY_NEW_TASK
  }
  context.startActivity(intent)
  ```
- **Programmatic Check:**
  ```kotlin
  val canDraw = Settings.canDrawOverlays(context)
  ```

---

### 2.4 Battery Optimization Whitelist (`REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`)
- **Purpose:** Android Doze mode suspends alarms and background workers when the phone is unplugged with the screen off. Whitelisting ensures the periodic 15-minute `UsageSyncWorker` runs consistently.
- **Programmatic Check:**
  ```kotlin
  val powerManager = context.getSystemService(Context.POWER_SERVICE) as PowerManager
  val isIgnoring = powerManager.isIgnoringBatteryOptimizations(context.packageName)
  ```

---

## 3. Transparency & Privacy Guarantees

1. **Zero Keystroke / Content Reading:** FocusStudyAgent does not declare accessibility flags that allow reading window text or monitoring user input.
2. **Local Decision Caching:** Window events are checked against the in-memory `PolicyCache` locally on the device, ensuring the accessibility event stream is never transmitted to foreign servers.
3. **Data Minimization:** Only aggregate durations (e.g. `{"package_name": "com.instagram.android", "duration_minutes": 45}`) are uploaded to the backend; granular per-second event logs remain ephemeral on the device.
