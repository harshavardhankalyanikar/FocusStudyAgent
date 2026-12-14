package com.focusstudyagent.companion.monitor

import android.content.Context
import android.content.SharedPreferences

/**
 * High-performance local cache for backend-enforced restriction rules and active study blocks.
 * Enables zero-latency (<10ms) interruption checks in AccessibilityService
 * only after the backend policy engine marks a package or focus block active.
 */
object PolicyCache {
    private const val PREFS_NAME = "focus_agent_policy_cache"
    private const val KEY_RESTRICTED_PACKAGES = "cached_blocked_packages_v2"
    private const val KEY_ACTIVE_STUDY_SESSION = "cached_active_study_session"
    private const val KEY_LAST_SYNC = "cached_last_sync_timestamp"

    private fun getPrefs(context: Context): SharedPreferences {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    }

    /**
     * Checks if a package is currently blocked locally (synced from backend decisions).
     * Never blocks apps unconditionally before backend rule evaluation.
     */
    fun isPackageRestricted(context: Context, packageName: String): Boolean {
        if (packageName.isBlank()) return false
        val blockedSet = getPrefs(context).getStringSet(KEY_RESTRICTED_PACKAGES, emptySet())
        return blockedSet?.contains(packageName) == true
    }

    /**
     * Updates the cached blocked package set from backend evaluation/sync.
     */
    fun updateRestrictedPackages(context: Context, packages: Collection<String>) {
        getPrefs(context).edit()
            .putStringSet(KEY_RESTRICTED_PACKAGES, HashSet(packages))
            .putLong(KEY_LAST_SYNC, System.currentTimeMillis())
            .apply()
    }

    /**
     * Marks a single package as temporarily blocked after backend returns INTERRUPT.
     */
    fun markPackageBlocked(context: Context, packageName: String) {
        val prefs = getPrefs(context)
        val current = HashSet(prefs.getStringSet(KEY_RESTRICTED_PACKAGES, emptySet()) ?: emptySet())
        current.add(packageName)
        prefs.edit().putStringSet(KEY_RESTRICTED_PACKAGES, current).apply()
    }

    /**
     * Clears a package from the blocked cache when backend returns ALLOW.
     */
    fun clearPackageBlock(context: Context, packageName: String) {
        val prefs = getPrefs(context)
        val current = HashSet(prefs.getStringSet(KEY_RESTRICTED_PACKAGES, emptySet()) ?: emptySet())
        if (current.remove(packageName)) {
            prefs.edit().putStringSet(KEY_RESTRICTED_PACKAGES, current).apply()
        }
    }

    /**
     * Stores active study session state locally.
     */
    fun setActiveStudySession(context: Context, active: Boolean, title: String? = null) {
        val prefs = getPrefs(context)
        prefs.edit()
            .putBoolean(KEY_ACTIVE_STUDY_SESSION, active)
            .putString("session_title", title ?: "")
            .apply()
    }

    fun isStudySessionActive(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_ACTIVE_STUDY_SESSION, false)
    }

    fun getActiveSessionTitle(context: Context): String {
        return getPrefs(context).getString("session_title", "Scheduled Focus Block") ?: "Scheduled Focus Block"
    }
}
