package com.focusstudyagent.companion

import android.content.Intent
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.focusstudyagent.companion.permission.PermissionManager
import com.focusstudyagent.companion.security.KeystoreManager
import com.focusstudyagent.companion.ui.InterruptionBlockerActivity
import com.focusstudyagent.companion.worker.UsageSyncWorker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

class MainActivity : AppCompatActivity() {

    private lateinit var tvPairingStatus: TextView
    private lateinit var tvDeviceInfo: TextView
    private lateinit var tvUsageStatus: TextView
    private lateinit var tvAccessibilityStatus: TextView
    private lateinit var tvOverlayStatus: TextView

    private lateinit var btnGrantUsage: Button
    private lateinit var btnGrantAccessibility: Button
    private lateinit var btnGrantOverlay: Button
    private lateinit var btnSubmitPair: Button
    private lateinit var btnTestInterruption: Button

    private lateinit var etBackendUrl: EditText
    private lateinit var etPairingCode: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        initViews()
        bindListeners()

        if (KeystoreManager.isPaired(this)) {
            UsageSyncWorker.schedulePeriodicSync(this)
            UsageSyncWorker.runImmediateSync(this)
        }
    }

    override fun onResume() {
        super.onResume()
        refreshStatus()
    }

    private fun initViews() {
        tvPairingStatus = findViewById(R.id.tv_pairing_status)
        tvDeviceInfo = findViewById(R.id.tv_device_info)
        tvUsageStatus = findViewById(R.id.tv_usage_status)
        tvAccessibilityStatus = findViewById(R.id.tv_accessibility_status)
        tvOverlayStatus = findViewById(R.id.tv_overlay_status)

        btnGrantUsage = findViewById(R.id.btn_grant_usage)
        btnGrantAccessibility = findViewById(R.id.btn_grant_accessibility)
        btnGrantOverlay = findViewById(R.id.btn_grant_overlay)
        btnSubmitPair = findViewById(R.id.btn_submit_pair)
        btnTestInterruption = findViewById(R.id.btn_test_interruption)

        etBackendUrl = findViewById(R.id.et_backend_url)
        etPairingCode = findViewById(R.id.et_pairing_code)

        etBackendUrl.setText(KeystoreManager.getBackendUrl(this))
        val fp = KeystoreManager.getOrCreateDeviceFingerprint(this)
        tvDeviceInfo.text = "Hardware Fingerprint: $fp"
    }

    private fun bindListeners() {
        btnGrantUsage.setOnClickListener {
            PermissionManager.openUsageAccessSettings(this)
        }

        btnGrantAccessibility.setOnClickListener {
            PermissionManager.openAccessibilitySettings(this)
        }

        btnGrantOverlay.setOnClickListener {
            PermissionManager.openOverlaySettings(this)
        }

        btnSubmitPair.setOnClickListener {
            val code = etPairingCode.text.toString().trim()
            val backendUrl = etBackendUrl.text.toString().trim()
            if (code.length != 6) {
                Toast.makeText(this, "Please enter a valid 6-digit pairing code", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }
            performPairing(code, backendUrl)
        }

        btnTestInterruption.setOnClickListener {
            val intent = InterruptionBlockerActivity.createIntent(
                context = this,
                packageName = "com.instagram.android",
                appLabel = "Instagram",
                reason = "Test daily limit of 60m reached.",
                actionId = "test_action_001",
                resourceTitle = "LeetCode - Two Sum & Binary Search",
                resourceUrl = "https://leetcode.com/problemset/all/",
                resourceType = "PRACTICE",
                resourceProvider = "LeetCode"
            )
            startActivity(intent)
        }
    }

    private fun refreshStatus() {
        val isPaired = KeystoreManager.isPaired(this)
        if (isPaired) {
            tvPairingStatus.text = "Status: Paired & Authorized"
            tvPairingStatus.setTextColor(Color.parseColor("#10B981"))
        } else {
            tvPairingStatus.text = "Status: Unpaired"
            tvPairingStatus.setTextColor(Color.parseColor("#EF4444"))
        }

        val hasUsage = PermissionManager.hasUsageAccessPermission(this)
        tvUsageStatus.text = if (hasUsage) "Active" else "Not Granted"
        tvUsageStatus.setTextColor(if (hasUsage) Color.parseColor("#10B981") else Color.parseColor("#EF4444"))
        btnGrantUsage.isEnabled = !hasUsage

        val hasAccessibility = PermissionManager.isAccessibilityServiceEnabled(this)
        tvAccessibilityStatus.text = if (hasAccessibility) "Active" else "Inactive"
        tvAccessibilityStatus.setTextColor(if (hasAccessibility) Color.parseColor("#10B981") else Color.parseColor("#EF4444"))
        btnGrantAccessibility.isEnabled = !hasAccessibility

        val hasOverlay = PermissionManager.hasOverlayPermission(this)
        tvOverlayStatus.text = if (hasOverlay) "Active" else "Not Granted"
        tvOverlayStatus.setTextColor(if (hasOverlay) Color.parseColor("#10B981") else Color.parseColor("#EF4444"))
        btnGrantOverlay.isEnabled = !hasOverlay
    }

    private fun performPairing(code: String, backendUrl: String) {
        val fingerprint = KeystoreManager.getOrCreateDeviceFingerprint(this)
        val deviceName = "${Build.MANUFACTURER} ${Build.MODEL}"

        CoroutineScope(Dispatchers.IO).launch {
            try {
                val url = URL("${backendUrl.trimEnd('/')}/devices/register")
                val conn = (url.openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    setRequestProperty("Content-Type", "application/json")
                    setRequestProperty("Accept", "application/json")
                    doOutput = true
                    connectTimeout = 8000
                    readTimeout = 8000
                }

                val jsonPayload = JSONObject().apply {
                    put("pairing_code", code)
                    put("device_name", deviceName)
                    put("device_fingerprint", fingerprint)
                    put("model", Build.MODEL)
                    put("android_version", Build.VERSION.RELEASE)
                }

                OutputStreamWriter(conn.outputStream).use { it.write(jsonPayload.toString()) }

                val responseCode = conn.responseCode
                if (responseCode == 200) {
                    val respText = conn.inputStream.bufferedReader().use { it.readText() }
                    val jsonResp = JSONObject(respText)
                    val token = jsonResp.getString("device_token")
                    val deviceId = jsonResp.getString("device_id")

                    KeystoreManager.saveDeviceCredentials(
                        this@MainActivity,
                        token = token,
                        deviceId = deviceId,
                        backendUrl = backendUrl
                    )

                    // Activate periodic usage synchronization
                    UsageSyncWorker.schedulePeriodicSync(this@MainActivity)

                    withContext(Dispatchers.Main) {
                        Toast.makeText(this@MainActivity, "Device paired successfully!", Toast.LENGTH_LONG).show()
                        refreshStatus()
                    }
                } else {
                    val errText = conn.errorStream?.bufferedReader()?.use { it.readText() } ?: "Pairing failed"
                    withContext(Dispatchers.Main) {
                        Toast.makeText(this@MainActivity, "Pairing error ($responseCode): $errText", Toast.LENGTH_LONG).show()
                    }
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    Toast.makeText(this@MainActivity, "Connection failed: ${e.message}", Toast.LENGTH_LONG).show()
                }
            }
        }
    }
}
