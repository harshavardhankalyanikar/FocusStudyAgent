# FocusStudyAgent - Authorization & Role-Based Access Control (RBAC)

## 1. Role-Based Access Control Model

FocusStudyAgent enforces strict, granular Role-Based Access Control (RBAC) across all endpoints. Permissions are granted to roles, and actors (Users or Companion Devices) assume exactly one active role per issued JWT token.

```
┌─────────────────────────────────────────────────────────────┐
│                       System Roles                          │
├─────────────────┬───────────────────────────────────────────┤
│ OWNER           │ Full administrative authority over        │
│                 │ accounts, devices, rules, and schedules.  │
├─────────────────┼───────────────────────────────────────────┤
│ DEVICE          │ Companion Android hardware token scoped   │
│                 │ exclusively to telemetry and commands.    │
├─────────────────┼───────────────────────────────────────────┤
│ AGENT           │ Autonomous daemon evaluating policies and │
│                 │ generating intervention recommendations.  │
└─────────────────┴───────────────────────────────────────────┘
```

---

## 2. Granular Permissions Matrix

The system defines 9 atomic permission codes:

| Permission Code | Description | OWNER | DEVICE | AGENT |
|---|---|:---:|:---:|:---:|
| `settings:manage` | Manage password, security, and scheduler controls | ✅ | ❌ | ❌ |
| `restrictions:manage` | Create, modify, and delete app usage limits | ✅ | ❌ | ❌ |
| `resources:manage` | Curate and weight educational study resources | ✅ | ❌ | ❌ |
| `schedules:manage` | Plan focus study sessions and schedule blocks | ✅ | ❌ | ❌ |
| `devices:manage` | Generate pairing codes, list and revoke devices | ✅ | ❌ | ❌ |
| `reports:view` | Inspect daily usage breakdowns and weekly trends | ✅ | ❌ | ❌ |
| `usage:submit` | Ingest application usage batches from mobile | ✅ | ✅ | ❌ |
| `commands:receive` | Receive, acknowledge, and execute interventions | ❌ | ✅ | ❌ |
| `agent:evaluate` | Query decision engine for real-time policy evaluation | ✅ | ✅ | ✅ |

---

## 3. Enforcement Mechanisms in Code

### 3.1 Granular Permission Dependency (`require_permission`)
In Python FastAPI, endpoints declare their required capability via dependency injection:

```python
@router.post("/study/resources", response_model=StudyResourceOut)
def create_resource(
    payload: StudyResourceCreate,
    actor: CurrentActor = Depends(require_permission("resources:manage")),
    db: Session = Depends(get_db)
):
    ...
```

If the actor's decoded JWT role lacks the specified permission, FastAPI immediately aborts the pipeline with:
`HTTP 403 Forbidden: Insufficient permissions. Requires 'resources:manage'.`

### 3.2 Device Isolation & Tenant Boundary Enforcement
In addition to role checks, mobile companion requests are bound to their physical device record:

```python
def verify_device_ownership(db: Session, device_id: str, actor: CurrentActor) -> Device:
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found.")

    # Prevent companion device A from querying or modifying companion device B
    if actor.actor_type == "DEVICE" and actor.device_id != device_id:
        raise HTTPException(status_code=403, detail="Device cannot access another device's resources.")
    
    # Prevent user A from accessing user B's devices
    if actor.actor_type == "USER" and device.user_id != actor.user_id:
        raise HTTPException(status_code=403, detail="You do not own this device.")

    return device
```

---

## 4. Principle of Least Privilege for Mobile Devices

Companion Android devices operate in untrusted physical environments. To prevent compromise of the entire account if a phone is lost or analyzed:
1. **No Administrative Rights:** A device token cannot alter daily limits, cannot add educational resources, cannot view account passwords, and cannot list other paired devices.
2. **Instant Remote Revocation:** The owner can revoke a companion device at any time from the dashboard (`DELETE /api/devices/:id`). This sets `is_active = false` in the database, causing `rbac.py` to immediately reject subsequent requests from that device.
