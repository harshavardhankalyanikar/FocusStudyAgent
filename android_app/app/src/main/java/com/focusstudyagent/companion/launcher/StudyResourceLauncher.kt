package com.focusstudyagent.companion.launcher

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Log
import java.util.regex.Pattern

/**
 * Handles redirection to educational applications, YouTube video lessons,
 * and learning websites (LeetCode, Coursera, NxtWave, Udemy, etc.).
 *
 * Implements fallback chains for deep links when native applications
 * are not installed on the Android device.
 */
object StudyResourceLauncher {
    private const val TAG = "StudyResourceLauncher"

    private val YOUTUBE_REGEX = Pattern.compile(
        "^.*(youtu.be\\/|v\\/|u\\/\\w\\/|embed\\/|watch\\?v=|\\&v=)([^#\\&\\?]*).*"
    )

    /**
     * Extracts YouTube video ID from various YouTube URL formats.
     */
    fun extractYouTubeVideoId(url: String?): String? {
        if (url.isNullOrEmpty()) return null
        val matcher = YOUTUBE_REGEX.matcher(url)
        return if (matcher.matches() && matcher.group(2)?.length == 11) {
            matcher.group(2)
        } else null
    }

    /**
     * Launches a study resource by target URL and/or target package name.
     * Tries deep link first, package intent second, and browser fallback third.
     *
     * @param context Application or Activity context.
     * @param targetUrl Web URL or deep link (e.g. YouTube, LeetCode, Coursera).
     * @param targetPackage Optional Android package name (e.g. org.coursera.android).
     * @return true if an activity was successfully resolved and launched, false otherwise.
     */
    fun launch(context: Context, targetUrl: String?, targetPackage: String? = null): Boolean {
        // Strategy 1: Dedicated Educational App package launch if specified
        if (!targetPackage.isNullOrEmpty()) {
            val packageIntent = context.packageManager.getLaunchIntentForPackage(targetPackage)
            if (packageIntent != null) {
                try {
                    packageIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    context.startActivity(packageIntent)
                    Log.i(TAG, "Successfully launched educational package: $targetPackage")
                    return true
                } catch (e: Exception) {
                    Log.w(TAG, "Failed to launch package $targetPackage directly, falling back to URL", e)
                }
            }
        }

        if (targetUrl.isNullOrEmpty()) {
            Log.e(TAG, "No valid target URL or package provided to launch")
            return false
        }

        // Strategy 2: YouTube Deep Link
        val youtubeId = extractYouTubeVideoId(targetUrl)
        if (youtubeId != null) {
            try {
                val appIntent = Intent(Intent.ACTION_VIEW, Uri.parse("vnd.youtube:$youtubeId")).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                context.startActivity(appIntent)
                Log.i(TAG, "Successfully launched native YouTube app for video: $youtubeId")
                return true
            } catch (e: ActivityNotFoundException) {
                Log.d(TAG, "YouTube app not installed, falling back to browser view")
            } catch (e: Exception) {
                Log.w(TAG, "Error launching YouTube app intent: ${e.message}")
            }
        }

        // Strategy 3: Standard Web URL via Browser Intent
        return try {
            val formattedUrl = if (!targetUrl.startsWith("http://") && !targetUrl.startsWith("https://")) {
                "https://$targetUrl"
            } else {
                targetUrl
            }

            val webIntent = Intent(Intent.ACTION_VIEW, Uri.parse(formattedUrl)).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(webIntent)
            Log.i(TAG, "Successfully launched browser study URL: $formattedUrl")
            true
        } catch (e: ActivityNotFoundException) {
            Log.e(TAG, "No browser or activity found to open URL: $targetUrl", e)
            false
        } catch (e: Exception) {
            Log.e(TAG, "Unexpected error launching study resource: ${e.message}", e)
            false
        }
    }
}
