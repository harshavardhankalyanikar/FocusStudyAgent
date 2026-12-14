# FocusStudyAgent - System Architecture Specification

## 1. System Overview

**FocusStudyAgent** is an autonomous, multi-tier, AI-powered productivity system engineered to monitor mobile application usage, identify distracting patterns, enforce focus policies, interrupt distracting applications via Android Accessibility services, and seamlessly redirect users to educational resources (LeetCode, Coursera, NxtWave, Udemy, YouTube lessons).

The system follows a strict separation of concerns across a clean monorepo architecture:

```mermaid
graph TD
    User([End User / Student])
    
    subgraph Client Layer
        WebUI["Pure ES6 / HTML5 / CSS3 Web Dashboard\n(Vanilla JS, Chart.js UMD)"]
        AndroidApp["Android Companion App (Kotlin)\nAccessibilityService & UsageStatsManager"]
    end
    
    subgraph Gateway Layer
        NodeGateway["Node.js / Express Security Gateway (Port 3000)\nHelmet, RateLimiter, Validator, Reverse Proxy"]
    end
    
    subgraph AI Backend Layer
        FastAPI["Python 3.12+ FastAPI AI Core (Port 8000)\nDecision Engine, Rule Evaluator, Memory Service"]
        APScheduler["APScheduler Background Service\nMidnight Hygiene & Health Checks"]
    end
    
    subgraph Data Layer
        SQLite[("SQLite Relational Database\nPRAGMA foreign_keys = ON\n18 Normalized Tables")]
    end

    User -->|Views Telemetry / Curates Schedules| WebUI
    User -->|Interacts on Mobile| AndroidApp
    WebUI -->|Same-Origin HTTP API Calls| NodeGateway
    NodeGateway -->|Proxy Requests + Forward JWT| FastAPI
    AndroidApp -->|Device Pairing & Telemetry Ingestion| NodeGateway
    AndroidApp -->|Direct Low-Latency AI Evaluation| FastAPI
    FastAPI -->|Synchronous SQLAlchemy 2.0 ORM| SQLite
    APScheduler -->|Scheduled Database Maintenance| SQLite
    FastAPI -.->|Evaluates Policy & Generates Interventions| AndroidApp
```

---

## 2. Component Responsibilities

### 2.1 Web Frontend (`frontend/`)
- **Technology:** Pure HTML5, Modern CSS3 with custom variables, ES6+ JavaScript modules, Chart.js (offline UMD bundle).
- **Design Philosophy:** Zero SPA frameworks (no React, Angular, or Vue). All API calls are strictly same-origin (`/api/*`).
- **Core Modules:**
  - `api.js`: Centralized `Fetch API` client handling Bearer JWT headers and automated 401 redirect handling.
  - `auth.js`: Session management, login, logout, and token storage in `localStorage`.
  - `dashboard.js`: Real-time metric cards, Doughnut chart for usage distribution, active session tracking.
  - `applications.js`: Catalog viewer and classification controls (daily limits, distraction flags).
  - `resources.js`: Educational resource curation (priority weighting, URL linking).
  - `schedule.js`: Recurring study block planning and live countdown indicators.
  - `agent.js`: Autonomous agent monitoring, manual killswitch, and live audit telemetry.
  - `reports.js`: Daily breakdown bar charts and 7-day comparative study trend line graphs.

### 2.2 Node.js Express Gateway (`node_server/`)
- **Technology:** Node.js v24+, Express.js, Helmet, Express Rate Limit.
- **Responsibilities:**
  - Serves compiled static assets with stringent Content Security Policies (`script-src 'self'`).
  - Acts as a reverse proxy, sanitizing and routing client traffic from `/api/*` to the Python FastAPI backend.
  - Enforces IP-based rate limiting (100 req/15 min general, 20 req/15 min auth endpoints).
  - Sanitizes server logs by redacting sensitive authentication parameters (`password`, `access_token`, `refresh_token`, `pairing_code`).
  - Translates network connection failures into structured `502 Bad Gateway` error responses.

### 2.3 Python FastAPI AI Core (`python_backend/`)
- **Technology:** Python 3.12+, FastAPI, Pydantic V2, SQLAlchemy 2.0, APScheduler, Argon2id.
- **Responsibilities:**
  - **Authentication & RBAC:** Argon2id password hashing, JWT creation/rotation, single-use 6-digit pairing code redemption.
  - **Decision Engine (`DecisionEngine`):** Deterministic priority-ordered rule execution (`ActiveStudySessionRule` -> `ScheduledStudyBlockRule` -> `DailyUsageThresholdRule`).
  - **Agent Cognitive Memory (`MemoryService`):** Long-term pattern mining (top distraction packages, peak distraction hours, consecutive study streaks, resource adoption rates).
  - **Background Automation (`APScheduler`):** Midnight database cleanup (purging expired pairing codes, sweeping revoked tokens, auto-closing stale sessions).

### 2.4 Android Companion Application (`android_app/`)
- **Technology:** Kotlin, Android SDK 35, Min SDK 26, `AccessibilityService`, `UsageStatsManager`, Android Keystore.
- **Responsibilities:**
  - **Window State Monitoring:** Intercepts `TYPE_WINDOW_STATE_CHANGED` events to identify foreground package names.
  - **Immediate Neutralization:** Calls `performGlobalAction(GLOBAL_ACTION_HOME)` to minimize distracting applications instantly without requiring root privileges.
  - **Full-Screen Redirection:** Launches `InterruptionBlockerActivity` with anti-bypass back navigation overrides.
  - **Resource Dispatcher:** Launches native YouTube deep links (`vnd.youtube:<id>`), educational application packages, or browser fallback URLs.
  - **Secure Storage:** Uses `EncryptedSharedPreferences` backed by hardware-isolated AES-256 GCM keys in the Android Keystore.

---

## 3. End-to-End Data Flows

### 3.1 Mobile Telemetry & Usage Ingestion Flow

```mermaid
sequenceDiagram
    autonumber
    participant USM as Android UsageStatsManager
    participant SyncWorker as UsageSyncWorker (WorkManager)
    participant Gateway as Node.js Gateway (:3000)
    participant Backend as Python FastAPI (:8000)
    participant DB as SQLite Database

    Note over USM,SyncWorker: Every 15 minutes or on App Foreground
    SyncWorker->>USM: queryUsageStats(INTERVAL_DAILY, startOfDay, now)
    USM-->>SyncWorker: List<UsageStats> (duration, pkgName)
    SyncWorker->>Gateway: POST /api/usage/report (Bearer Device Token)
    Gateway->>Backend: Reverse Proxy POST /usage/report
    Backend->>Backend: Authenticate Device Token (RBAC: usage:submit)
    Backend->>DB: Upsert UsageRecord (device_id, pkg_name, date, duration_seconds)
    DB-->>Backend: Records Persisted
    Backend-->>Gateway: HTTP 200 OK {"success": true}
    Gateway-->>SyncWorker: HTTP 200 OK
```

### 3.2 Distraction Interception & Intervention Flow

```mermaid
sequenceDiagram
    autonumber
    participant User as End User
    participant DistractedApp as Instagram / TikTok
    participant AccessService as FocusAccessibilityService
    participant BlockerUI as InterruptionBlockerActivity
    participant Backend as Python AI Core (:8000)
    participant DB as SQLite Database

    User->>DistractedApp: Opens App
    DistractedApp->>AccessService: TYPE_WINDOW_STATE_CHANGED (com.instagram.android)
    AccessService->>AccessService: Check PolicyCache (<10ms fast path)
    
    par Immediate Neutralization
        AccessService->>DistractedApp: performGlobalAction(GLOBAL_ACTION_HOME)
    and AI Evaluation & Resource Recommendation
        AccessService->>Backend: POST /agent/evaluate {"package_name": "com.instagram.android"}
        Backend->>DB: Query Restrictions, Schedules & UsageRecords
        Backend->>Backend: Evaluate Rules (DailyUsageThresholdRule triggered)
        Backend->>DB: Fetch Highest-Priority StudyResource (LeetCode)
        Backend->>DB: Create AgentDecision & AgentAction (Status: PENDING)
        Backend-->>AccessService: HTTP 200 {"action": "INTERRUPT", "resource": {"url": "https://leetcode.com"}}
    end

    AccessService->>BlockerUI: Start Activity (FLAG_ACTIVITY_NEW_TASK | SINGLE_TOP)
    BlockerUI-->>User: Displays Fullscreen Blocker + Study Resource Card
    User->>BlockerUI: Back Button Pressed
    BlockerUI->>BlockerUI: Anti-Bypass: Override back-press -> Navigate to Home
```

### 3.3 Study Resource Launching & Command Acknowledgement Flow

```mermaid
sequenceDiagram
    autonumber
    participant User as End User
    participant BlockerUI as InterruptionBlockerActivity
    participant Launcher as StudyResourceLauncher
    participant YouTubeApp as YouTube App / Browser
    participant Backend as Python FastAPI (:8000)
    participant DB as SQLite Database

    User->>BlockerUI: Taps "Launch Study Resource ↗"
    BlockerUI->>Launcher: launch(context, "https://youtu.be/xyz")
    Launcher->>Launcher: extractYouTubeVideoId("xyz")
    
    alt Native App Installed
        Launcher->>YouTubeApp: Intent(ACTION_VIEW, "vnd.youtube:xyz")
    else Browser Fallback
        Launcher->>YouTubeApp: Intent(ACTION_VIEW, "https://youtube.com/watch?v=xyz")
    end

    BlockerUI->>Backend: POST /agent/actions/{actionId}/acknowledge {"status": "EXECUTED"}
    Backend->>DB: Update AgentAction status="EXECUTED", executed_at=NOW()
    DB-->>Backend: Updated
    Backend-->>BlockerUI: HTTP 200 OK {"success": true}
    BlockerUI->>BlockerUI: finish()
```

---

## 4. Security Architecture

### 4.1 Defense-in-Depth Layering
1. **Network Boundary:** Node.js Express Gateway operates as the single public-facing entry point. It strips non-standard headers, enforces strict CORS policies, and proxies traffic internally to FastAPI.
2. **Rate Limiting:** Enforces distinct limits using `express-rate-limit`:
   - Authentication endpoints: Max 20 requests per 15 minutes per IP.
   - Standard API endpoints: Max 100 requests per 15 minutes per IP.
3. **Password Security:** Passwords are never stored in plaintext. They are hashed using **Argon2id** with memory cost `m=65536` (64 MB), iterations `t=3`, and parallelism `p=2`.
4. **Token Lineage & Reuse Detection:** JWT refresh tokens include a unique `family_id`. When a refresh token is presented, a new token pair is issued and the old refresh token is marked revoked. If a revoked token is replayed, the entire lineage is invalidated immediately.
5. **Mobile Credential Protection:** Companion device tokens are protected by Android Keystore hardware-backed keys (`MasterKey.KeyScheme.AES256_GCM`).

---

## 5. Deployment Architecture

```
                          Internet / LAN
                                │
                                ▼
                   ┌─────────────────────────┐
                   │  Node.js Express Proxy  │  Port 3000
                   │  - Static Asset Server  │
                   │  - Rate Limiter & Helmet│
                   └────────────┬────────────┘
                                │ Internal Loopback (127.0.0.1)
                                ▼
                   ┌─────────────────────────┐
                   │    Python FastAPI       │  Port 8000
                   │    - AI Decision Engine │
                   │    - APScheduler Daemon │
                   └────────────┬────────────┘
                                │ File Storage
                                ▼
                   ┌─────────────────────────┐
                   │     SQLite Database     │  focus_study_agent.db
                   │     (PRAGMA FK = ON)    │
                   └─────────────────────────┘
```
