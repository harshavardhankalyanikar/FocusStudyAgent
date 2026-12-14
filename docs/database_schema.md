# FocusStudyAgent - Database Schema Specification

## 1. Entity-Relationship Overview

FocusStudyAgent uses an SQLite relational database with strict foreign-key enforcement (`PRAGMA foreign_keys = ON`). The schema contains **18 normalized tables** organized into 6 functional domains:

```mermaid
erDiagram
    users ||--o{ user_roles : "assigned"
    roles ||--o{ user_roles : "granted"
    roles ||--o{ role_permissions : "contains"
    permissions ||--o{ role_permissions : "included_in"

    users ||--o{ devices : "registers"
    users ||--o{ pairing_codes : "requests"
    users ||--o{ refresh_tokens : "owns"

    application_catalog ||--o{ app_classifications : "categorized_by"
    users ||--o{ app_classifications : "defines"
    devices ||--o{ usage_records : "reports"

    users ||--o{ restrictions : "configures"
    restrictions ||--o{ restriction_schedules : "scheduled_in"
    users ||--o{ study_resources : "curates"
    users ||--o{ study_schedules : "plans"
    users ||--o{ study_sessions : "completes"
    study_resources ||--o{ study_sessions : "utilizes"

    users ||--o{ agent_decisions : "evaluated_for"
    agent_decisions ||--o{ agent_actions : "triggers"
    devices ||--o{ agent_actions : "dispatched_to"
    users ||--o{ audit_logs : "audited"
```

---

## 2. Table Definitions

### 2.1 Identity & Access Domain

#### `users`
- `id` VARCHAR(36) PRIMARY KEY
- `username` VARCHAR(64) UNIQUE NOT NULL
- `email` VARCHAR(128) UNIQUE NOT NULL
- `hashed_password` VARCHAR(256) NOT NULL (Argon2id hash)
- `is_active` BOOLEAN NOT NULL DEFAULT 1
- `created_at` DATETIME NOT NULL
- `updated_at` DATETIME NOT NULL

#### `roles`
- `id` VARCHAR(36) PRIMARY KEY
- `name` VARCHAR(32) UNIQUE NOT NULL (`OWNER`, `DEVICE`, `AGENT`)
- `description` VARCHAR(255)

#### `permissions`
- `id` VARCHAR(36) PRIMARY KEY
- `code` VARCHAR(64) UNIQUE NOT NULL
- `description` VARCHAR(255)

#### `role_permissions`
- `id` VARCHAR(36) PRIMARY KEY
- `role_id` VARCHAR(36) NOT NULL (FK -> `roles.id`, ON DELETE CASCADE)
- `permission_id` VARCHAR(36) NOT NULL (FK -> `permissions.id`, ON DELETE CASCADE)
- UNIQUE (`role_id`, `permission_id`)

#### `user_roles`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `role_id` VARCHAR(36) NOT NULL (FK -> `roles.id`, ON DELETE CASCADE)
- UNIQUE (`user_id`, `role_id`)

---

### 2.2 Device & Session Management Domain

#### `devices`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `device_name` VARCHAR(128) NOT NULL
- `device_fingerprint` VARCHAR(256) UNIQUE NOT NULL
- `model` VARCHAR(64)
- `android_version` VARCHAR(32)
- `is_active` BOOLEAN NOT NULL DEFAULT 1
- `registered_at` DATETIME NOT NULL
- `last_seen_at` DATETIME NOT NULL

#### `pairing_codes`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `code_hash` VARCHAR(64) UNIQUE NOT NULL (SHA-256 of 6-digit code)
- `expires_at` DATETIME NOT NULL
- `is_consumed` BOOLEAN NOT NULL DEFAULT 0
- `created_at` DATETIME NOT NULL

#### `refresh_tokens`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `token_hash` VARCHAR(64) UNIQUE NOT NULL (SHA-256)
- `family_id` VARCHAR(36) NOT NULL (Lineage tracking)
- `is_revoked` BOOLEAN NOT NULL DEFAULT 0
- `expires_at` DATETIME NOT NULL
- `created_at` DATETIME NOT NULL

---

### 2.3 Application Telemetry Domain

#### `application_catalog`
- `id` VARCHAR(36) PRIMARY KEY
- `package_name` VARCHAR(128) UNIQUE NOT NULL
- `app_name` VARCHAR(128) NOT NULL
- `icon_url` VARCHAR(256)
- `default_category` VARCHAR(64) NOT NULL DEFAULT 'General'

#### `app_classifications`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `package_name` VARCHAR(128) NOT NULL (FK -> `application_catalog.package_name`, ON DELETE CASCADE)
- `classification` VARCHAR(32) NOT NULL DEFAULT 'DISTRACTING'
- `daily_limit_minutes` INTEGER NOT NULL DEFAULT 60
- `is_monitored` BOOLEAN NOT NULL DEFAULT 1
- `updated_at` DATETIME NOT NULL
- UNIQUE (`user_id`, `package_name`)

#### `usage_records`
- `id` VARCHAR(36) PRIMARY KEY
- `device_id` VARCHAR(36) NOT NULL (FK -> `devices.id`, ON DELETE CASCADE)
- `package_name` VARCHAR(128) NOT NULL
- `usage_date` DATE NOT NULL
- `duration_seconds` INTEGER NOT NULL DEFAULT 0
- `session_count` INTEGER NOT NULL DEFAULT 1
- `last_event_timestamp` DATETIME NOT NULL
- UNIQUE (`device_id`, `package_name`, `usage_date`)

---

### 2.4 Focus Restrictions & Study Resources Domain

#### `restrictions`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `target_type` VARCHAR(32) NOT NULL (`APPLICATION`, `CATEGORY`)
- `target_identifier` VARCHAR(128) NOT NULL
- `threshold_minutes` INTEGER NOT NULL DEFAULT 30
- `action_on_exceed` VARCHAR(32) NOT NULL DEFAULT 'INTERRUPT'
- `is_enabled` BOOLEAN NOT NULL DEFAULT 1
- `created_at` DATETIME NOT NULL

#### `restriction_schedules`
- `id` VARCHAR(36) PRIMARY KEY
- `restriction_id` VARCHAR(36) NOT NULL (FK -> `restrictions.id`, ON DELETE CASCADE)
- `day_of_week` INTEGER NOT NULL (0=Mon, 6=Sun)
- `start_time` VARCHAR(5) NOT NULL (HH:MM)
- `end_time` VARCHAR(5) NOT NULL (HH:MM)

#### `study_resources`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `name` VARCHAR(128) NOT NULL
- `url` VARCHAR(512) NOT NULL
- `category` VARCHAR(64) NOT NULL DEFAULT 'Website'
- `subject` VARCHAR(64) NOT NULL
- `priority` INTEGER NOT NULL DEFAULT 3 (1-5)
- `is_enabled` BOOLEAN NOT NULL DEFAULT 1
- `created_at` DATETIME NOT NULL

#### `study_schedules`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `subject` VARCHAR(128) NOT NULL
- `start_time` VARCHAR(5) NOT NULL (HH:MM)
- `end_time` VARCHAR(5) NOT NULL (HH:MM)
- `break_interval_minutes` INTEGER NOT NULL DEFAULT 10
- `days_of_week` VARCHAR(128) NOT NULL DEFAULT 'Mon,Tue,Wed,Thu,Fri'
- `is_active` BOOLEAN NOT NULL DEFAULT 1
- `created_at` DATETIME NOT NULL

#### `study_sessions`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `device_id` VARCHAR(36) (FK -> `devices.id`, ON DELETE SET NULL)
- `resource_id` VARCHAR(36) (FK -> `study_resources.id`, ON DELETE SET NULL)
- `subject` VARCHAR(128) NOT NULL
- `start_time` DATETIME NOT NULL
- `end_time` DATETIME
- `duration_minutes` INTEGER NOT NULL DEFAULT 0
- `is_completed` BOOLEAN NOT NULL DEFAULT 0
- `notes` TEXT

---

### 2.5 Agent Autonomy & Audit Domain

#### `agent_decisions`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) NOT NULL (FK -> `users.id`, ON DELETE CASCADE)
- `device_id` VARCHAR(36) (FK -> `devices.id`, ON DELETE SET NULL)
- `package_name` VARCHAR(128)
- `action` VARCHAR(32) NOT NULL (`ALLOW`, `INTERRUPT`, `LAUNCH_STUDY`)
- `explanation` TEXT NOT NULL
- `rule_triggered` VARCHAR(128)
- `timestamp` DATETIME NOT NULL

#### `agent_actions`
- `id` VARCHAR(36) PRIMARY KEY
- `decision_id` VARCHAR(36) NOT NULL (FK -> `agent_decisions.id`, ON DELETE CASCADE)
- `device_id` VARCHAR(36) NOT NULL (FK -> `devices.id`, ON DELETE CASCADE)
- `action_type` VARCHAR(32) NOT NULL (`INTERRUPT`, `LAUNCH_URL`, `LOCK_APP`)
- `payload` TEXT NOT NULL DEFAULT '{}'
- `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING' (`PENDING`, `SENT`, `EXECUTED`, `FAILED`)
- `idempotency_key` VARCHAR(64) UNIQUE NOT NULL
- `created_at` DATETIME NOT NULL
- `executed_at` DATETIME

#### `audit_logs`
- `id` VARCHAR(36) PRIMARY KEY
- `user_id` VARCHAR(36) (FK -> `users.id`, ON DELETE SET NULL)
- `actor_type` VARCHAR(32) NOT NULL (`USER`, `DEVICE`, `AGENT`)
- `action` VARCHAR(64) NOT NULL
- `resource` VARCHAR(128) NOT NULL
- `details` TEXT NOT NULL DEFAULT '{}'
- `timestamp` DATETIME NOT NULL

---

## 3. Migration and Backup Strategy

1. **Alembic Versioning:** Schema migrations are tracked in `python_backend/alembic`. Re-running migrations executes cleanly via `alembic upgrade head`.
2. **Foreign Key Verification:** In SQLite, foreign keys are inactive by default. Every connection activates constraints via:
   ```python
   @event.listens_for(Engine, "connect")
   def set_sqlite_pragma(dbapi_connection, connection_record):
       cursor = dbapi_connection.cursor()
       cursor.execute("PRAGMA foreign_keys=ON")
       cursor.close()
   ```
3. **Automated Backups:**
   - SQLite atomic backup command: `sqlite3 focus_study_agent.db ".backup 'backups/focus_agent_$(date +%F).db'"`
