package com.focusstudyagent.companion.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityServiceInfo
import android.app.KeyguardManager
import android.content.Intent
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import com.focusstudyagent.companion.monitor.PolicyCache
import com.focusstudyagent.companion.network.FocusApiClient
import com.focusstudyagent.companion.ui.InterruptionBlockerActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch

/**
 * Core Accessibility Service responsible for real-time foreground application detection
 * and distraction interruption.
 *
 * When an application violation or active study block is detected, it performs:
 * 1. Global action HOME to immediately minimize the distracting app.
 * 2. Launches InterruptionBlockerActivity to redirect user to educational alternatives.
 */
class FocusAccessibilityService : AccessibilityService() {

    private val serviceJob = Job()
    private val serviceScope = CoroutineScope(Dispatchers.Main + serviceJob)

    private var lastInterceptedPackage: String? = null
    private var lastInterceptionTimeMs: Long = 0
    private val lastAllowedCheckMs = HashMap<String, Long>()

    companion object {
        private const val TAG = "FocusAccessibility"
        private const val DEBOUNCE_WINDOW_MS = 1500L
        private const val ALLOW_CHECK_COOLDOWN_MS = 10_000L

        private val SYSTEM_PACKAGES = setOf(
            "android",
            "com.android.systemui",
            "com.android.settings",
            "com.android.launcher",
            "com.android.launcher3",
            "com.google.android.apps.nexuslauncher",
            "com.google.android.permissioncontroller",
            "com.sec.android.app.launcher",
            "com.miui.home",
            "com.huawei.android.launcher",
            "com.oppo.launcher",
            "com.bbk.launcher2",
            "com.vivo.launcher"
        )
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        Log.i(TAG, "FocusAccessibilityService connected and monitoring foreground windows.")

        // Configure event filters programmatically as additional safety
        val info = serviceInfo ?: AccessibilityServiceInfo()
        info.eventTypes = AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED
        info.feedbackType = AccessibilityServiceInfo.FEEDBACK_GENERIC
        info.flags = AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS or
                     AccessibilityServiceInfo.FLAG_INCLUDE_NOT_IMPORTANT_VIEWS
        info.notificationTimeout = 100
        serviceInfo = info
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event == null || event.eventType != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) {
            return
        }

        val keyguardManager = getSystemService(KEYGUARD_SERVICE) as KeyguardManager
        if (keyguardManager.isKeyguardLocked) {
            return
        }

        val packageName = event.packageName?.toString() ?: return
        if (shouldIgnorePackage(packageName)) {
            return
        }

        val currentTime = System.currentTimeMillis()
        if (packageName == lastInterceptedPackage && (currentTime - lastInterceptionTimeMs) < DEBOUNCE_WINDOW_MS) {
            return
        }

        // Fast Path 1: Check high-speed local policy cache (<10ms)
        val isLocallyRestricted = PolicyCache.isPackageRestricted(this, packageName)
        val isStudySessionActive = PolicyCache.isStudySessionActive(this)

        if (isLocallyRestricted || isStudySessionActive) {
            lastInterceptedPackage = packageName
            lastInterceptionTimeMs = currentTime
            triggerInterruption(
                packageName = packageName,
                reason = if (isStudySessionActive) {
                    "Study session active: ${PolicyCache.getActiveSessionTitle(this)}"
                } else {
                    "Daily usage limit reached for $packageName"
                },
                actionId = null,
                resourceTitle = "LeetCode - Daily Coding Problem",
                resourceUrl = "https://leetcode.com/problemset/all/",
                resourceType = "PRACTICE",
                resourceProvider = "LeetCode"
            )
            return
        }

        // Path 2: Real-time query to Python backend AI Decision Engine (with 10s allow cooldown per app)
        val lastAllowed = lastAllowedCheckMs[packageName] ?: 0L
        if ((currentTime - lastAllowed) < ALLOW_CHECK_COOLDOWN_MS) {
            return
        }

        serviceScope.launch(Dispatchers.IO) {
            try {
                val eval = FocusApiClient.evaluateApplication(applicationContext, packageName)
                if (eval.isRestricted && (eval.action == "INTERRUPT" || eval.action == "INTERRUPT_AND_REDIRECT")) {
                    lastInterceptedPackage = packageName
                    lastInterceptionTimeMs = System.currentTimeMillis()
                    lastAllowedCheckMs.remove(packageName)

                    launch(Dispatchers.Main) {
                        triggerInterruption(
                            packageName = packageName,
                            reason = eval.reason ?: "Focus policy enforced",
                            actionId = eval.actionId,
                            resourceTitle = eval.resourceTitle ?: "Educational Resource",
                            resourceUrl = eval.resourceUrl ?: "https://leetcode.com",
                            resourceType = eval.resourceType ?: "COURSE",
                            resourceProvider = eval.resourceProvider ?: "FocusStudyAgent"
                        )
                    }
                } else {
                    lastAllowedCheckMs[packageName] = System.currentTimeMillis()
                    PolicyCache.clearPackageBlock(applicationContext, packageName)
                }
            } catch (e: Exception) {
                Log.w(TAG, "Error evaluating foreground package $packageName: ${e.message}")
            }
        }
    }

    private fun shouldIgnorePackage(packageName: String): Boolean {
        if (packageName.isBlank()) return true
        if (packageName == applicationContext.packageName) return true
        if (SYSTEM_PACKAGES.contains(packageName)) return true
        return false
    }

    /**
     * Executes the intervention: navigates away from the distracted app
     * and shows the full-screen blocker UI with study redirection.
     */
    private fun triggerInterruption(
        packageName: String,
        reason: String,
        actionId: String?,
        resourceTitle: String,
        resourceUrl: String,
        resourceType: String,
        resourceProvider: String
    ) {
        val keyguardManager = getSystemService(KEYGUARD_SERVICE) as KeyguardManager
        if (keyguardManager.isKeyguardLocked) {
            return
        }

        Log.w(TAG, "INTERRUPTING distracted package: $packageName ($reason)")

        // Step 1: Minimize distracted app immediately via accessibility global action
        performGlobalAction(GLOBAL_ACTION_HOME)

        // Step 2: Display redirection activity with study resource
        val intent = InterruptionBlockerActivity.createIntent(
            context = this,
            packageName = packageName,
            reason = reason,
            actionId = actionId,
            resourceTitle = resourceTitle,
            resourceUrl = resourceUrl,
            resourceType = resourceType,
            resourceProvider = resourceProvider
        )
        startActivity(intent)
    }

    override fun onInterrupt() {
        Log.w(TAG, "FocusAccessibilityService was interrupted by the system.")
    }

    override fun onDestroy() {
        super.onDestroy()
        serviceJob.cancel()
        Log.i(TAG, "FocusAccessibilityService destroyed.")
    }
}
