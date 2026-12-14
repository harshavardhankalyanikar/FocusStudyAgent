package com.focusstudyagent.companion.security

import android.content.Context
import android.content.SharedPreferences
import android.os.Build
import android.provider.Settings
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.util.UUID

/**
 * Manages device cryptographic credentials backed by the Android Keystore.
 * Uses EncryptedSharedPreferences to protect scoped Bearer tokens and device keys.
 */
object KeystoreManager {
    private const val PREFS_FILE_NAME = "focus_agent_secure_keystore"
    private const val KEY_DEVICE_TOKEN = "device_bearer_token"
    private const val KEY_DEVICE_ID = "device_registered_id"
    private const val KEY_BACKEND_URL = "agent_backend_base_url"
    private const val KEY_HARDWARE_FINGERPRINT = "hardware_unique_fingerprint"
    private const val DEFAULT_BACKEND_URL = "http://10.0.2.2:3000/api" // Default Android emulator host loopback

    private fun getEncryptedPrefs(context: Context): SharedPreferences {
        return try {
            val masterKey = MasterKey.Builder(context)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build()

            EncryptedSharedPreferences.create(
                context,
                PREFS_FILE_NAME,
                masterKey,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
            )
        } catch (e: Exception) {
            // Fallback to standard private preferences in test/emulation environments
            context.getSharedPreferences(PREFS_FILE_NAME, Context.MODE_PRIVATE)
        }
    }

    fun getOrCreateDeviceFingerprint(context: Context): String {
        val prefs = getEncryptedPrefs(context)
        var fp = prefs.getString(KEY_HARDWARE_FINGERPRINT, null)
        if (fp.isNullOrEmpty()) {
            val androidId = Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: ""
            fp = "hw_${Build.MANUFACTURER}_${Build.MODEL}_${androidId.ifEmpty { UUID.randomUUID().toString() }}"
            prefs.edit().putString(KEY_HARDWARE_FINGERPRINT, fp).apply()
        }
        return fp
    }

    fun saveDeviceCredentials(context: Context, token: String, deviceId: String, backendUrl: String? = null) {
        val prefs = getEncryptedPrefs(context)
        prefs.edit()
            .putString(KEY_DEVICE_TOKEN, token)
            .putString(KEY_DEVICE_ID, deviceId)
            .putString(KEY_BACKEND_URL, backendUrl ?: DEFAULT_BACKEND_URL)
            .apply()
    }

    fun getDeviceToken(context: Context): String? {
        return getEncryptedPrefs(context).getString(KEY_DEVICE_TOKEN, null)
    }

    fun getDeviceId(context: Context): String? {
        return getEncryptedPrefs(context).getString(KEY_DEVICE_ID, null)
    }

    fun getBackendUrl(context: Context): String {
        return getEncryptedPrefs(context).getString(KEY_BACKEND_URL, DEFAULT_BACKEND_URL) ?: DEFAULT_BACKEND_URL
    }

    fun isPaired(context: Context): Boolean {
        return !getDeviceToken(context).isNullOrEmpty() && !getDeviceId(context).isNullOrEmpty()
    }

    fun clearCredentials(context: Context) {
        getEncryptedPrefs(context).edit().clear().apply()
    }
}
