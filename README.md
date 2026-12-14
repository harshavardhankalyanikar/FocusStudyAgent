# FocusStudyAgent (AI-Powered Mobile Focus & Study Redirection Agent)

An end-to-end, secure, multi-tier AI productivity system that monitors mobile application usage, evaluates distracting activities against user-defined study schedules and usage limits, immediately interrupts distracting applications via native Android Accessibility services, and redirects users to educational resources (LeetCode, Coursera, NxtWave, Udemy, YouTube lessons).

---

## 1. Quick Start

### 1.1 Launch the Complete Full-Stack System
To start both the Python FastAPI AI backend and the Node.js Express Gateway concurrently:

```cmd
scripts\run_all.bat
```

Access the applications at:
- **Web Dashboard / UI:** [http://localhost:3000](http://localhost:3000)
- **Node.js API Gateway:** [http://localhost:3000/api](http://localhost:3000/api)
- **Python FastAPI Core:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive OpenAPI Documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 1.2 Run All Multi-Layer Automated Tests
To run all 7 automated test suites across all layers (Frontend, Gateway, Python Backend, Android, Security, Integration):

```cmd
scripts\test_all.bat
```

**Verification Status:** **245 / 245 Automated Checks Passing (100% Green)**.

---

## 2. Architecture & Tech Stack

```
Browser Dashboard (HTML5, CSS3, ES6 JavaScript, Chart.js UMD)
       │  (Strict Same-Origin REST API, Bearer JWT, CSP Headers)
       ▼
Node.js + Express.js API Gateway (Port 3000)
       │  (Helmet, Rate Limiting, Request Validation, Sanitized Logging, Reverse Proxy)
       ▼
Python 3.12+ FastAPI AI Core (Port 8000)
       ├─ Authentication & RBAC (Argon2id, JWT Access + Token Family Rotation)
       ├─ Decision Engine & Rules (Compound rules: sessions, schedules, thresholds)
       ├─ Cognitive Agent Memory (Habit patterns, study streaks, resource adoption)
       ├─ SQLAlchemy 2.0 ORM & SQLite Persistence (18 Normalized tables, PRAGMA foreign_keys = ON)
       ├─ APScheduler (Daily midnight maintenance, token purging, sync checks)
       └─ Device Management (Single-use 6-digit pairing code exchange)
       ▲
       │  (Encrypted REST, Scoped Bearer Tokens, Hardware Fingerprint Binding)
       ▼
Android Companion Application (Kotlin, Android SDK 35, Min SDK 26)
       ├─ UsageStatsManager (Foreground app detection & duration tracking)
       ├─ AccessibilityService (Real-time window interception, GLOBAL_ACTION_HOME)
       ├─ Blocker UI (InterruptionBlockerActivity with anti-bypass back override)
       ├─ Study Resource Launcher (YouTube deep links, package intents, browser fallbacks)
       ├─ WorkManager (UsageSyncWorker periodic 15-minute background sync)
       └─ Android Keystore (MasterKey AES-256 GCM encrypted preferences)
```

---

## 3. Directory Layout

```
FocusStudyAgent/
├── frontend/                     # Pure ES6 / HTML5 / CSS3 Web Dashboard
│   ├── public/                   # Static HTML entry points (index.html, login.html)
│   ├── css/                      # Custom property design system (styles.css, components.css)
│   ├── js/                       # Modular ES6 controllers (dashboard, apps, resources, etc.)
│   └── assets/                   # Offline vendor libraries (chart.umd.min.js)
├── node_server/                  # Node.js Express Reverse Proxy & Security Gateway
│   ├── src/                      # Gateway controllers, middleware, and reverse proxy service
│   └── tests/                    # Gateway automated test suite (gateway.test.js)
├── python_backend/               # Python 3.12+ FastAPI Core & AI Decision Engine
│   ├── app/                      # Auth, RBAC, Agent, Decision Engine, Memory, Scheduling
│   │   ├── api/v1/               # Versioned REST API routers
│   │   ├── database/             # SQLAlchemy session and initialization
│   │   ├── models/               # 18 Normalized database tables
│   │   └── schemas/              # Pydantic V2 validation schemas
│   └── tests/                    # Pytest test modules (50 automated unit/integration tests)
├── android_app/                  # Native Kotlin Android Studio Companion App
│   ├── app/src/main/             # AndroidManifest, XML layouts, and Kotlin source code
│   │   ├── java/.../companion/   # Launcher, Monitor, Network, Permission, Security, Service, UI
│   │   └── res/                  # Material3 layouts (activity_main.xml, activity_blocker.xml)
├── docs/                         # Comprehensive Technical Documentation
│   ├── architecture.md           # System blueprints and Mermaid data flows
│   ├── api_documentation.md      # OpenAPI REST endpoint specifications
│   ├── authentication.md         # Argon2id and JWT token family rotation protocol
│   ├── authorization.md          # RBAC model and 9-permission matrix
│   ├── android_permissions.md    # Android system capabilities and privacy guarantees
│   ├── database_schema.md        # 18-Table ER specifications and constraints
│   └── testing_report.md         # Full test suite execution logs and security audits
└── scripts/                      # Automation & Verification Scripts
    ├── run_all.bat               # Master full-stack application launcher
    ├── test_all.bat              # Master multi-layer test runner
    ├── verify_phase1.py          # Monorepo prerequisite verification
    ├── test_phase2_frontend.py   # Frontend DOM and syntax verification
    ├── test_phase8_android.py    # Android permissions and skeleton verification
    ├── test_phase9_interruption.py # Android blocker and regex deep link verification
    └── test_phase11_e2e_integration.py # 18-Step full-lifecycle integration test
```

---

## 4. Manual Setup & Running Instructions

### 4.1 Python Backend
1. Open PowerShell and navigate to `python_backend`:
   ```powershell
   cd python_backend
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Initialize database and start the API:
   ```powershell
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

### 4.2 Node.js Express Gateway
1. Open a new terminal and navigate to `node_server`:
   ```powershell
   cd node_server
   npm.cmd install
   npm.cmd start
   ```

### 4.3 Android Companion App
1. Open `android_app` in **Android Studio Ladybug (or newer)**.
2. Sync Project with Gradle Files (`Gradle Sync`).
3. Connect an Android device or launch an emulator (Android 8.0+ / API 26+).
4. Run the application:
   - On the onboarding screen, tap **Grant** next to `Usage Access`, `Accessibility Service`, and `Display Over Other Apps`.
   - On the Web Dashboard ([http://localhost:3000](http://localhost:3000)), click **Pair New Companion** to generate a 6-digit code.
   - Enter the 6-digit code into the Android app and tap **Authorize & Pair**.

---

## 5. Security & Privacy Guarantees

- **Zero Monolithic SPA Overhead:** Zero React, Angular, or Vue; zero client-side virtual DOM memory leaks.
- **Argon2id Password Hashing:** 64 MB memory cost (`m=65536`), 3 iterations (`t=3`), 2 threads (`p=2`).
- **Token Family Invalidation (RFC 6819):** Replaying a rotated refresh token invalidates the entire token lineage.
- **Hardware-Isolated Mobile Credentials:** Device Bearer tokens stored in Android Keystore using AES-256 GCM.
- **Sanctioned Android Execution:** Distraction interruption uses `performGlobalAction(GLOBAL_ACTION_HOME)` without requiring root permissions.
- **Zero Content Scraping:** Accessibility service sets `canRetrieveWindowContent="false"`, inspecting only foreground package names.
- **Data Minimization:** Only aggregated application durations are reported; raw window text is never read or stored.

---

## 6. Technical Documentation References

For deep architectural and implementation specifications, see the [docs/](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/) folder:
- [System Architecture & Flows](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/architecture.md)
- [REST API Reference](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/api_documentation.md)
- [Authentication & Cryptography](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/authentication.md)
- [Role-Based Access Control (RBAC)](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/authorization.md)
- [Android System Permissions](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/android_permissions.md)
- [Database Relational Schema](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/database_schema.md)
- [Multi-Layer Testing Report](file:///C:/Users/ADMIN/Desktop/ComeUp/FocusStudyAgent/docs/testing_report.md)
