# FocusStudyAgent - Complete REST API Specification

## 1. Global Conventions

- **Base URL (Gateway):** `http://localhost:3000/api`
- **Direct Backend URL:** `http://127.0.0.1:8000`
- **Content Type:** `application/json`
- **Authentication:** HTTP Bearer token via `Authorization: Bearer <JWT_ACCESS_TOKEN>` header.
- **Date Format:** ISO 8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`) or `YYYY-MM-DD`.

---

## 2. Authentication Endpoints

### 2.1 Register Owner Account
- **Path:** `POST /api/auth/register`
- **Auth Required:** None (Rate Limited: 20 req/15 min)
- **Request Body:**
  ```json
  {
    "username": "student_alice",
    "email": "alice@focusagent.com",
    "password": "SecurePassword123!"
  }
  ```
- **Validation Rules:**
  - `username`: 3–64 characters, alphanumeric and underscores only.
  - `email`: Valid RFC 5322 email string.
  - `password`: Minimum 8 characters, at least 1 uppercase letter, 1 lowercase letter, 1 digit, and 1 special character.
- **Responses:**
  - `201 Created`: User successfully registered.
    ```json
    {
      "id": "e2d098bc-...",
      "username": "student_alice",
      "email": "alice@focusagent.com",
      "is_active": true,
      "created_at": "2026-11-27T08:00:00Z"
    }
    ```
  - `400 Bad Request`: Email or username already taken.
  - `422 Unprocessable Entity`: Validation failure.

### 2.2 Authenticate & Obtain Tokens
- **Path:** `POST /api/auth/login`
- **Auth Required:** None (Rate Limited: 20 req/15 min)
- **Request Body:**
  ```json
  {
    "username": "alice@focusagent.com",
    "password": "SecurePassword123!"
  }
  ```
- **Responses:**
  - `200 OK`: Successful authentication.
    ```json
    {
      "access_token": "eyJhbGciOiJIUzI1Ni...",
      "refresh_token": "eyJhbGciOiJIUzI1Ni...",
      "token_type": "bearer",
      "expires_in": 900,
      "role": "OWNER"
    }
    ```
  - `401 Unauthorized`: Invalid credentials.

### 2.3 Rotate Refresh Token
- **Path:** `POST /api/auth/refresh`
- **Auth Required:** None
- **Request Body:**
  ```json
  {
    "refresh_token": "eyJhbGciOiJIUzI1Ni..."
  }
  ```
- **Responses:**
  - `200 OK`: Returns new access token and rotated refresh token.
  - `401 Unauthorized`: Token expired or token family revoked due to detected replay attack.

---

## 3. Dashboard Endpoints

### 3.1 Fetch Live Dashboard Telemetry
- **Path:** `GET /api/dashboard`
- **Auth Required:** Bearer Token (`reports:view` or `OWNER`)
- **Responses:**
  - `200 OK`:
    ```json
    {
      "total_usage_today_minutes": 105,
      "distracting_usage_today_minutes": 45,
      "remaining_limit_minutes": 75,
      "total_study_time_minutes": 60,
      "interruption_count": 2,
      "active_session": {
        "id": "sess-123",
        "subject": "Data Structures",
        "duration_minutes": 25
      },
      "upcoming_schedule": {
        "id": "sched-456",
        "subject": "Algorithms",
        "start_time": "18:00",
        "end_time": "20:00"
      },
      "recent_decisions": [],
      "usage_breakdown": {
        "distracting_minutes": 45,
        "educational_minutes": 40,
        "unrestricted_minutes": 20
      }
    }
    ```

---

## 4. Application Management Endpoints

### 4.1 List Applications Catalog
- **Path:** `GET /api/applications`
- **Auth Required:** Bearer Token
- **Responses:**
  - `200 OK`: Returns monitored mobile apps with classification and accumulated usage.

### 4.2 Update Application Classification & Limit
- **Path:** `PUT /api/applications/:package_name`
- **Auth Required:** Bearer Token (`restrictions:manage`)
- **Request Body:**
  ```json
  {
    "classification": "DISTRACTING",
    "daily_limit_minutes": 30,
    "is_monitored": true
  }
  ```
- **Responses:**
  - `200 OK`: Updated classification confirmed.

---

## 5. Study Management Endpoints

### 5.1 List Study Resources
- **Path:** `GET /api/study/resources`
- **Auth Required:** Bearer Token

### 5.2 Create Study Resource
- **Path:** `POST /api/study/resources`
- **Auth Required:** Bearer Token (`resources:manage`)
- **Request Body:**
  ```json
  {
    "name": "LeetCode Two Sum",
    "url": "https://leetcode.com/problems/two-sum",
    "category": "Practice",
    "subject": "Computer Science",
    "priority": 5,
    "is_enabled": true
  }
  ```
- **Responses:**
  - `201 Created`: Resource successfully registered.

### 5.3 Create Study Schedule
- **Path:** `POST /api/study/schedules`
- **Auth Required:** Bearer Token (`schedules:manage`)
- **Request Body:**
  ```json
  {
    "subject": "Daily Deep Work Block",
    "start_time": "09:00",
    "end_time": "12:00",
    "break_interval_minutes": 10,
    "days_of_week": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    "is_active": true
  }
  ```

### 5.4 Start / Conclude Active Study Session
- **Start:** `POST /api/study/sessions/start` (`{"subject": "Algorithms", "resource_id": "res-uuid"}`)
- **End:** `POST /api/study/sessions/end` (`{"session_id": "sess-uuid", "notes": "Solved 3 questions."}`)

---

## 6. Device Management & Companion Pairing

### 6.1 Generate Single-Use Pairing Code
- **Path:** `POST /api/devices/pair`
- **Auth Required:** Bearer Token (`devices:manage`)
- **Responses:**
  - `200 OK`:
    ```json
    {
      "pairing_code": "849201",
      "expires_at": "2026-11-27T08:05:00Z",
      "qr_payload": "focusagent://pair?code=849201&user=user-uuid"
    }
    ```

### 6.2 Companion Device Registration
- **Path:** `POST /api/devices/register`
- **Auth Required:** None (Code-Authenticated)
- **Request Body:**
  ```json
  {
    "pairing_code": "849201",
    "device_fingerprint": "hw_pixel9_fp_38491",
    "device_name": "Pixel 9 Pro",
    "model": "Pixel 9 Pro",
    "android_version": "Android 15"
  }
  ```
- **Responses:**
  - `200 OK`:
    ```json
    {
      "success": true,
      "device_id": "dev-uuid",
      "device_name": "Pixel 9 Pro",
      "device_token": "eyJhbGciOiJIUzI1Ni...",
      "token_type": "bearer"
    }
    ```
  - `400 Bad Request`: Code expired or already redeemed.

---

## 7. Mobile Telemetry & Policy Evaluation

### 7.1 Submit Usage Batch
- **Path:** `POST /api/usage/report`
- **Auth Required:** Bearer Device Token (`usage:submit`)
- **Request Body:**
  ```json
  {
    "events": [
      {
        "package_name": "com.instagram.android",
        "app_name": "Instagram",
        "duration_seconds": 2700,
        "session_count": 5,
        "timestamp": "2026-11-27T08:00:00Z"
      }
    ]
  }
  ```
- **Responses:**
  - `200 OK`: `{"success": true, "records_processed": 1}`

### 7.2 Evaluate Policy for Foreground Package
- **Path:** `POST /api/agent/evaluate`
- **Auth Required:** Bearer Token (`agent:evaluate`)
- **Request Body:**
  ```json
  {
    "device_id": "dev-uuid",
    "package_name": "com.instagram.android",
    "force_reevaluation": true
  }
  ```
- **Responses:**
  - `200 OK`:
    ```json
    {
      "status": "RUNNING",
      "decision_id": "dec-uuid",
      "action_taken": "INTERRUPT",
      "reason": "Daily limit of 30m exceeded (45m recorded)",
      "rule_triggered": "DailyUsageThresholdRule",
      "package_name": "com.instagram.android",
      "application_name": "Instagram",
      "action_generated": true,
      "action_id": "act-uuid",
      "redirect_url": "https://leetcode.com/problemset/all/",
      "resource_name": "LeetCode Algorithms"
    }
    ```

### 7.3 Acknowledge Intervention Command
- **Path:** `POST /api/agent/actions/:action_id/acknowledge`
- **Auth Required:** Bearer Device Token (`commands:receive`)
- **Request Body:** `{"status": "EXECUTED"}`
- **Responses:**
  - `200 OK`: `{"success": true, "message": "Action acknowledged."}`

---

## 8. Analytical Reports

### 8.1 Daily Analytics Report
- **Path:** `GET /api/reports/daily?target_date=YYYY-MM-DD`
- **Auth Required:** Bearer Token (`reports:view`)
- **Responses:**
  - `200 OK`: Returns usage minutes, distraction minutes, study minutes, interruptions, and app breakdown.

### 8.2 Weekly Trends Report
- **Path:** `GET /api/reports/weekly?end_date=YYYY-MM-DD`
- **Auth Required:** Bearer Token (`reports:view`)
- **Responses:**
  - `200 OK`: Returns 7-day array of day labels, study hours, and distracting hours.

### 8.3 Learning Progress & Cognitive Memory
- **Path:** `GET /api/reports/learning-progress`
- **Auth Required:** Bearer Token (`reports:view`)
- **Responses:**
  - `200 OK`: Returns study streak days, total hours, and top distraction trends.
