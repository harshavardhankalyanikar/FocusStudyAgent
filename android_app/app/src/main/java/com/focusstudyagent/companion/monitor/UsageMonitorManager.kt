
package com.focusstudyagent.companion.monitor

import android.app.usage.UsageEvents
import android.app.usage.UsageStatsManager
import android.content.Context
import android.content.pm.PackageManager
import java.util.Calendar

data class AppUsageItem(
    val packageName: String,
    val appLabel: String,
    val totalForegroundTimeMs: Long,
    val launchCount: Int
)

object UsageMonitorManager {

    fun getForegroundPackage(context: Context): String? {
        val manager = context.getSystemService(
            Context.USAGE_STATS_SERVICE
        ) as? UsageStatsManager ?: return null

        val endTime = System.currentTimeMillis()
        val startTime = endTime - 10_000

        val events = manager.queryEvents(startTime, endTime)
        val event = UsageEvents.Event()
        var lastForegroundPackage: String? = null

        while (events.hasNextEvent()) {
            events.getNextEvent(event)

            if (
                event.eventType == UsageEvents.Event.ACTIVITY_RESUMED ||
                event.eventType == UsageEvents.Event.MOVE_TO_FOREGROUND
            ) {
                lastForegroundPackage = event.packageName
            }
        }

        return lastForegroundPackage
    }

    fun getDailyUsageSummary(context: Context): List<AppUsageItem> {
        val manager = context.getSystemService(
            Context.USAGE_STATS_SERVICE
        ) as? UsageStatsManager ?: return emptyList()

        val calendar = Calendar.getInstance().apply {
            set(Calendar.HOUR_OF_DAY, 0)
            set(Calendar.MINUTE, 0)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }

        val startTime = calendar.timeInMillis
        val endTime = System.currentTimeMillis()

        val stats = manager.queryUsageStats(
            UsageStatsManager.INTERVAL_DAILY,
            startTime,
            endTime
        ) ?: return emptyList()

        val packageManager = context.packageManager
        val results = mutableListOf<AppUsageItem>()

        for (item in stats) {
            val durationMs = item.totalTimeInForeground

            if (durationMs > 0 && !isSystemApp(item.packageName)) {
                val label = try {
                    val appInfo = packageManager.getApplicationInfo(
                        item.packageName, 0
                    )
                    packageManager.getApplicationLabel(appInfo).toString()
                } catch (e: PackageManager.NameNotFoundException) {
                    item.packageName
                }

                results.add(
                    AppUsageItem(
                        packageName = item.packageName,
                        appLabel = label,
                        totalForegroundTimeMs = durationMs,
                        launchCount = 0
                    )
                )
            }
        }

        return results
    }

    private fun isSystemApp(packageName: String): Boolean {
        return packageName.startsWith("com.android.systemui") ||
                packageName == "com.google.android.inputmethod.latin" ||
                packageName == "android"
    }
}
