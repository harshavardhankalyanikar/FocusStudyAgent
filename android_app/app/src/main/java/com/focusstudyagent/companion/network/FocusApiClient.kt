package com.focusstudyagent.companion.network

import android.content.Context
import android.util.Log
import com.focusstudyagent.companion.security.KeystoreManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

/**
 * Handles resilient HTTP communication with the FocusStudyAgent Node.js Gateway / Python Backend.
 * Uses native HttpURLConnection and JSON parsing without heavy external network dependencies.
 */
object FocusApiClient {
    private const val TAG = "FocusApiClient"
    private const val CONNECT_TIMEOUT_MS = 5000
    private const val READ_TIMEOUT_MS = 5000

    data class PairResult(
        val success: Boolean,
        val deviceId: String? = null,
        val accessToken: String? = null,
        val errorMessage: String? = null
    )

    data class EvaluateResult(
        val isRestricted: Boolean,
        val action: String,
        val reason: String?,
        val actionId: String?,
        val resourceId: String?,
        val resourceTitle: String?,
        val resourceUrl: String?,
        val resourceType: String?,
        val resourceProvider: String?
    )

    /**
     * Authenticates and pairs the device with a 6-digit dashboard pairing code.
     */
    suspend fun pairDevice(
        context: Context,
        pairingCode: String,
        backendBaseUrl: String? = null
    ): PairResult = withContext(Dispatchers.IO) {
        val baseUrl = backendBaseUrl ?: KeystoreManager.getBackendUrl(context)
        val endpoint = "$baseUrl/devices/pair"
        val fingerprint = KeystoreManager.getOrCreateDeviceFingerprint(context)

        val payload = JSONObject().apply {
            put("pairing_code", pairingCode.trim())
            put("device_fingerprint", fingerprint)
            put("model", "${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}")
            put("os_version", "Android ${android.os.Build.VERSION.RELEASE} (SDK ${android.os.Build.VERSION.SDK_INT})")
        }

        try {
            val url = URL(endpoint)
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = CONNECT_TIMEOUT_MS
                readTimeout = READ_TIMEOUT_MS
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                doOutput = true
            }

            OutputStreamWriter(conn.outputStream).use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val statusCode = conn.responseCode
            if (statusCode in 200..299) {
                val responseStr = conn.inputStream.bufferedReader().use(BufferedReader::readText)
                val json = JSONObject(responseStr)
                val token = json.getString("access_token")
                val deviceId = json.getString("device_id")

                // Securely persist in Android Keystore
                KeystoreManager.saveDeviceCredentials(context, token, deviceId, baseUrl)

                Log.i(TAG, "Device paired successfully: deviceId=$deviceId")
                PairResult(success = true, deviceId = deviceId, accessToken = token)
            } else {
                val errorStream = conn.errorStream?.bufferedReader()?.use(BufferedReader::readText)
                val errorMsg = try {
                    JSONObject(errorStream ?: "").optString("detail", "Pairing failed with HTTP $statusCode")
                } catch (e: Exception) {
                    "Pairing failed with HTTP $statusCode"
                }
                Log.w(TAG, "Pairing error: $errorMsg")
                PairResult(success = false, errorMessage = errorMsg)
            }
        } catch (e: Exception) {
            Log.e(TAG, "Network exception during pairing", e)
            PairResult(success = false, errorMessage = e.message ?: "Network error connecting to backend")
        }
    }

    /**
     * Evaluates foreground package against active policies on Python backend.
     */
    suspend fun evaluateApplication(
        context: Context,
        packageName: String,
        currentDurationMinutes: Int = 0
    ): EvaluateResult = withContext(Dispatchers.IO) {
        val token = KeystoreManager.getDeviceToken(context)
        val deviceId = KeystoreManager.getDeviceId(context)
        val baseUrl = KeystoreManager.getBackendUrl(context)

        if (token.isNullOrEmpty() || deviceId.isNullOrEmpty()) {
            return@withContext defaultAllowResult("Device is not paired")
        }

        val endpoint = "$baseUrl/agent/evaluate"
        val payload = JSONObject().apply {
            put("device_id", deviceId)
            put("package_name", packageName)
            put("duration_minutes", currentDurationMinutes)
        }

        try {
            val url = URL(endpoint)
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 3000
                readTimeout = 3000
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Authorization", "Bearer $token")
                doOutput = true
            }

            OutputStreamWriter(conn.outputStream).use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val statusCode = conn.responseCode
            if (statusCode in 200..299) {
                val responseStr = conn.inputStream.bufferedReader().use(BufferedReader::readText)
                val json = JSONObject(responseStr)

                val isRestricted = json.optBoolean("is_restricted", false)
                val action = json.optString("action", "ALLOW")
                val reason = json.optString("reason", null)
                val actionId = json.optString("action_id", null)

                var resId: String? = null
                var resTitle: String? = null
                var resUrl: String? = null
                var resType: String? = null
                var resProvider: String? = null

                if (json.has("recommended_resource") && !json.isNull("recommended_resource")) {
                    val resObj = json.getJSONObject("recommended_resource")
                    resId = resObj.optString("id", null)
                    resTitle = resObj.optString("title", null)
                    resUrl = resObj.optString("url", null)
                    resType = resObj.optString("resource_type", null)
                    resProvider = resObj.optString("provider", null)
                }

                EvaluateResult(
                    isRestricted = isRestricted,
                    action = action,
                    reason = reason,
                    actionId = actionId,
                    resourceId = resId,
                    resourceTitle = resTitle,
                    resourceUrl = resUrl,
                    resourceType = resType,
                    resourceProvider = resProvider
                )
            } else {
                Log.w(TAG, "Evaluate call returned HTTP $statusCode")
                defaultAllowResult("Server returned HTTP $statusCode")
            }
        } catch (e: Exception) {
            Log.e(TAG, "Network exception evaluating package $packageName: ${e.message}")
            defaultAllowResult(e.message)
        }
    }

    /**
     * Reports app usage entries batch from Android UsageStatsManager.
     */
    suspend fun reportUsage(
        context: Context,
        entries: List<JSONObject>
    ): Boolean = withContext(Dispatchers.IO) {
        val token = KeystoreManager.getDeviceToken(context)
        val deviceId = KeystoreManager.getDeviceId(context)
        val baseUrl = KeystoreManager.getBackendUrl(context)

        if (token.isNullOrEmpty() || deviceId.isNullOrEmpty() || entries.isEmpty()) {
            return@withContext false
        }

        val endpoint = "$baseUrl/usage/report"
        val payload = JSONObject().apply {
            put("events", JSONArray(entries))
        }

        try {
            val url = URL(endpoint)
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = CONNECT_TIMEOUT_MS
                readTimeout = READ_TIMEOUT_MS
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Authorization", "Bearer $token")
                doOutput = true
            }

            OutputStreamWriter(conn.outputStream).use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val statusCode = conn.responseCode
            statusCode in 200..299
        } catch (e: Exception) {
            Log.e(TAG, "Failed to submit usage report: ${e.message}")
            false
        }
    }

    /**
     * Acknowledges an intervention action as EXECUTED.
     */
    suspend fun acknowledgeAction(
        context: Context,
        actionId: String,
        status: String = "EXECUTED"
    ): Boolean = withContext(Dispatchers.IO) {
        val token = KeystoreManager.getDeviceToken(context)
        val baseUrl = KeystoreManager.getBackendUrl(context)

        if (token.isNullOrEmpty() || actionId.isEmpty()) {
            return@withContext false
        }

        val endpoint = "$baseUrl/agent/actions/$actionId/acknowledge"
        val payload = JSONObject().apply {
            put("status", status)
        }

        try {
            val url = URL(endpoint)
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 3000
                readTimeout = 3000
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                setRequestProperty("Authorization", "Bearer $token")
                doOutput = true
            }

            OutputStreamWriter(conn.outputStream).use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val statusCode = conn.responseCode
            statusCode in 200..299
        } catch (e: Exception) {
            Log.w(TAG, "Failed to acknowledge action $actionId: ${e.message}")
            false
        }
    }

    private fun defaultAllowResult(reason: String?): EvaluateResult {
        return EvaluateResult(
            isRestricted = false,
            action = "ALLOW",
            reason = reason,
            actionId = null,
            resourceId = null,
            resourceTitle = null,
            resourceUrl = null,
            resourceType = null,
            resourceProvider = null
        )
    }
}
