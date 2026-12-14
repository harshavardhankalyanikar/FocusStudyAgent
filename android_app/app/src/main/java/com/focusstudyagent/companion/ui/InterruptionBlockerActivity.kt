package com.focusstudyagent.companion.ui

import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import android.widget.Button
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import com.focusstudyagent.companion.R
import com.focusstudyagent.companion.launcher.StudyResourceLauncher
import com.focusstudyagent.companion.network.FocusApiClient
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/**
 * Fullscreen interruption activity displayed when an application is restricted.
 * Provides immediate feedback on policy enforcement and redirects the user
 * to an educational resource (LeetCode, Coursera, YouTube tutorial, etc.).
 *
 * Implements anti-bypass controls: hardware/gesture back navigates to Home
 * rather than returning to the intercepted distracting application.
 */
class InterruptionBlockerActivity : AppCompatActivity() {

    private val activityScope = CoroutineScope(Dispatchers.Main)

    private var targetPackage: String? = null
    private var actionId: String? = null
    private var resourceUrl: String? = null
    private var resourceTitle: String? = null

    companion object {
        const val EXTRA_PACKAGE_NAME = "extra_package_name"
        const val EXTRA_APP_LABEL = "extra_app_label"
        const val EXTRA_REASON = "extra_reason"
        const val EXTRA_ACTION_ID = "extra_action_id"
        const val EXTRA_RESOURCE_ID = "extra_resource_id"
        const val EXTRA_RESOURCE_TITLE = "extra_resource_title"
        const val EXTRA_RESOURCE_URL = "extra_resource_url"
        const val EXTRA_RESOURCE_TYPE = "extra_resource_type"
        const val EXTRA_RESOURCE_PROVIDER = "extra_resource_provider"

        fun createIntent(
            context: Context,
            packageName: String,
            appLabel: String? = null,
            reason: String? = null,
            actionId: String? = null,
            resourceTitle: String? = null,
            resourceUrl: String? = null,
            resourceType: String? = null,
            resourceProvider: String? = null
        ): Intent {
            return Intent(context, InterruptionBlockerActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
                putExtra(EXTRA_PACKAGE_NAME, packageName)
                putExtra(EXTRA_APP_LABEL, appLabel)
                putExtra(EXTRA_REASON, reason)
                putExtra(EXTRA_ACTION_ID, actionId)
                putExtra(EXTRA_RESOURCE_TITLE, resourceTitle)
                putExtra(EXTRA_RESOURCE_URL, resourceUrl)
                putExtra(EXTRA_RESOURCE_TYPE, resourceType)
                putExtra(EXTRA_RESOURCE_PROVIDER, resourceProvider)
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Ensure activity appears over lock screen if needed
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(
                WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
            )
        }

        setContentView(R.layout.activity_blocker)

        // Read intent extras
        targetPackage = intent.getStringExtra(EXTRA_PACKAGE_NAME) ?: "Unknown Application"
        val appLabel = intent.getStringExtra(EXTRA_APP_LABEL) ?: targetPackage
        val reason = intent.getStringExtra(EXTRA_REASON) ?: "Application is restricted during scheduled study block."
        actionId = intent.getStringExtra(EXTRA_ACTION_ID)
        resourceTitle = intent.getStringExtra(EXTRA_RESOURCE_TITLE) ?: "LeetCode - Algorithms Practice"
        resourceUrl = intent.getStringExtra(EXTRA_RESOURCE_URL) ?: "https://leetcode.com/problemset/all/"
        val resourceType = intent.getStringExtra(EXTRA_RESOURCE_TYPE) ?: "PRACTICE"
        val resourceProvider = intent.getStringExtra(EXTRA_RESOURCE_PROVIDER) ?: "LeetCode"

        // Bind Views
        val tvDistractingApp = findViewById<TextView>(R.id.tv_distracting_app)
        val tvBlockReason = findViewById<TextView>(R.id.tv_block_reason)
        val tvResourceTitle = findViewById<TextView>(R.id.tv_resource_title)
        val tvResourceType = findViewById<TextView>(R.id.tv_resource_type)
        val tvResourceProvider = findViewById<TextView>(R.id.tv_resource_provider)
        val tvResourceUrl = findViewById<TextView>(R.id.tv_resource_url)
        val btnLaunchStudy = findViewById<Button>(R.id.btn_launch_study)
        val btnReturnHome = findViewById<Button>(R.id.btn_return_home)

        // Set UI Data
        tvDistractingApp.text = "$appLabel ($targetPackage)"
        tvBlockReason.text = reason
        tvResourceTitle.text = resourceTitle
        tvResourceType.text = resourceType
        tvResourceProvider.text = "Platform: $resourceProvider"
        tvResourceUrl.text = resourceUrl

        // Primary Action: Launch Study Resource
        btnLaunchStudy.setOnClickListener {
            val launched = StudyResourceLauncher.launch(this, resourceUrl, null)
            if (launched && !actionId.isNullOrEmpty() && actionId != "test_action_001") {
                activityScope.launch(Dispatchers.IO) {
                    FocusApiClient.acknowledgeAction(applicationContext, actionId!!, "EXECUTED")
                }
            }
            finish()
        }

        // Secondary Action: Return to Home Launcher
        btnReturnHome.setOnClickListener {
            navigateToHome()
        }

        // Anti-Bypass: Intercept Android Back Navigation
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                // Prevent falling back into the distracting app
                navigateToHome()
            }
        })
    }

    private fun navigateToHome() {
        val homeIntent = Intent(Intent.ACTION_MAIN).apply {
            addCategory(Intent.CATEGORY_HOME)
            flags = Intent.FLAG_ACTIVITY_NEW_TASK
        }
        startActivity(homeIntent)
        finish()
    }
}
