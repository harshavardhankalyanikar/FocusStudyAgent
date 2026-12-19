
package com.focusstudyagent.companion.worker

import android.content.Context
import android.util.Log
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.focusstudyagent.companion.monitor.UsageMonitorManager
import com.focusstudyagent.companion.network.FocusApiClient
import com.focusstudyagent.companion.permission.PermissionManager
import com.focusstudyagent.companion.security.KeystoreManager
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/**
 * Background worker responsible for gathering daily app usage stats
 * and reporting them to the backend.
 */
class UsageSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : CoroutineWorker(appContext, workerParams) {

    companion object {
        private const val TAG = "UsageSyncWorker"
        const val PERIODIC_WORK_TAG = "focus_agent_periodic_usage_sync"

        fun schedulePeriodicSync(context: Context) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()

            val syncRequest =
                PeriodicWorkRequestBuilder<UsageSyncWorker>(
                    15, TimeUnit.MINUTES
                )
                    .setConstraints(constraints)
                    .addTag(PERIODIC_WORK_TAG)
                    .build()

            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                PERIODIC_WORK_TAG,
                ExistingPeriodicWorkPolicy.KEEP,
                syncRequest
            )

            Log.i(TAG, "Enqueued periodic usage sync worker.")
        }

        fun runImmediateSync(context: Context) {
            val request = OneTimeWorkRequestBuilder<UsageSyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .build()

            WorkManager.getInstance(context).enqueue(request)
            Log.i(TAG, "Enqueued immediate one-time usage sync worker.")
        }
    }

    override suspend fun doWork(): Result {
        Log.i(TAG, "Executing background usage synchronization...")

        if (!KeystoreManager.isPaired(applicationContext)) {
            Log.w(TAG, "Device is not yet paired with backend. Skipping usage sync.")
            return Result.success()
        }

        if (!PermissionManager.hasUsageAccessPermission(applicationContext)) {
            Log.w(TAG, "Usage access permission not granted. Skipping sync.")
            return Result.success()
        }

        return try {
            val summaries =
                UsageMonitorManager.getDailyUsageSummary(applicationContext)

            if (summaries.isEmpty()) {
                Log.i(TAG, "No app usage recorded for the current day.")
                return Result.success()
            }

            val nowIso = java.time.Instant.now().toString()
            val localUsageDate = java.time.LocalDate.now().toString()
            val events = summaries.map { summary ->
                JSONObject().apply {
                    put("package_name", summary.packageName)
                    put("app_name", summary.appLabel)
                    put("duration_seconds", (summary.totalForegroundTimeMs / 1000).toInt().coerceAtLeast(0))
                    put("session_count", summary.launchCount.coerceAtLeast(1))
                    put("timestamp", nowIso)
                    put("usage_date", localUsageDate)
                }
            }

            val success =
                FocusApiClient.reportUsage(applicationContext, events)

            if (success) {
                Log.i(TAG, "Successfully synced ${events.size} usage records.")
                Result.success()
            } else {
                Log.w(TAG, "Failed to submit usage records. Retrying...")
                Result.retry()
            }
        } catch (e: Exception) {
            Log.e(TAG, "Exception during usage synchronization", e)
            Result.retry()
        }
    }
}
