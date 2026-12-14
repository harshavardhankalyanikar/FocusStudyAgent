package com.focusstudyagent.companion.receiver

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import com.focusstudyagent.companion.security.KeystoreManager
import com.focusstudyagent.companion.worker.UsageSyncWorker

/**
 * Resumes FocusStudyAgent monitoring and background synchronization
 * whenever the Android device reboots or the application package is updated.
 */
class BootCompletedReceiver : BroadcastReceiver() {

    companion object {
        private const val TAG = "BootReceiver"
    }

    override fun onReceive(context: Context, intent: Intent?) {
        val action = intent?.action
        Log.i(TAG, "Received broadcast action: $action")

        if (Intent.ACTION_BOOT_COMPLETED == action || Intent.ACTION_MY_PACKAGE_REPLACED == action) {
            if (KeystoreManager.isPaired(context)) {
                Log.i(TAG, "Device is paired. Scheduling periodic usage sync worker on boot.")
                UsageSyncWorker.schedulePeriodicSync(context)
            } else {
                Log.d(TAG, "Device not paired yet. Periodic sync will be activated post pairing.")
            }
        }
    }
}
