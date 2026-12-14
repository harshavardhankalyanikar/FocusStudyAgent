# FocusStudyAgent - Authentication & Token Security Architecture

## 1. Password Hashing (Argon2id)

To protect user credentials against hardware-accelerated dictionary attacks (GPUs and ASICs), FocusStudyAgent implements **Argon2id**—the winner of the Password Hashing Competition (PHC)—via the `argon2-cffi` library.

### Parameters Configuration
- **Memory Cost (`m`):** `65,536 KiB` (64 MB of RAM required per hash).
- **Time Cost / Iterations (`t`):** `3` iterations.
- **Parallelism (`p`):** `2` concurrent threads.
- **Hash Length:** `32 bytes`.
- **Salt Length:** `16 bytes` (cryptographically random, generated per user).

### Security Rationale
Traditional algorithms like SHA-256 or MD5 offer zero resistance to GPU parallelism. Even standard bcrypt has fixed memory limitations. Argon2id provides hybrid defense against both side-channel cache attacks (Argon2i) and GPU memory-bandwidth attacks (Argon2d).

---

## 2. JWT Architecture & Token Lifecycle

Authentication tokens are digitally signed JSON Web Tokens (JWT) adhering to RFC 7519 using HMAC-SHA256 (`HS256`).

```
┌────────────────────────────────────────────────────────┐
│                      JWT Claims                        │
├────────────────────────────────────────────────────────┤
│ sub:        "user-uuid-1234"                           │
│ email:      "alice@focusagent.com"                     │
│ role:       "OWNER" | "DEVICE" | "AGENT"               │
│ token_type: "access" | "device" | "refresh"            │
│ family_id:  "fam-uuid-5678"  (Refresh tokens only)     │
│ device_id:  "dev-uuid-9999"  (Device tokens only)      │
│ iat:        1732694400                                 │
│ exp:        1732695300 (15 minutes for access tokens)  │
└────────────────────────────────────────────────────────┘
```

### Token Types & Lifespans
1. **Access Tokens (`access`):**
   - **Lifespan:** 15 minutes.
   - **Storage:** Frontend in-memory / session storage.
   - **Purpose:** Fast, stateless verification by FastAPI on every API request.
2. **Refresh Tokens (`refresh`):**
   - **Lifespan:** 7 days.
   - **Storage:** Stored in the database (`refresh_tokens` table) as SHA-256 hashes (`token_hash`).
   - **Purpose:** Enables rolling access token renewal without requiring re-entry of passwords.
3. **Device Tokens (`device`):**
   - **Lifespan:** Long-lived (30 days), revocable instantly by the owner.
   - **Storage:** Stored inside the Android Keystore on the companion hardware.

---

## 3. Refresh Token Rotation & Family Revocation Protocol

To mitigate the risk of token theft, FocusStudyAgent implements **Token Rotation with Automatic Lineage Invalidation** (RFC 6819 Section 5.2.2.3):

```mermaid
sequenceDiagram
    autonumber
    participant Client as Legitimate User
    participant Attacker as Malicious Actor
    participant Server as FastAPI Auth Service
    participant DB as RefreshToken Table

    Note over Client,Server: User logs in; receives RT1 (Family A)
    Client->>Server: POST /auth/refresh {"refresh_token": "RT1"}
    Server->>DB: Verify RT1 is active and not revoked
    Server->>DB: Mark RT1 is_revoked = true
    Server->>DB: Store RT2 (Family A, active)
    Server-->>Client: Returns AT2 + RT2

    Note over Attacker,Server: Attacker obtains leaked RT1 and attempts replay
    Attacker->>Server: POST /auth/refresh {"refresh_token": "RT1"}
    Server->>DB: Query RT1 -> Found: is_revoked == TRUE!
    Note over Server,DB: Replay attack detected! Compromised lineage.
    Server->>DB: Revoke all tokens where family_id == "Family A"
    Server-->>Attacker: HTTP 401 Unauthorized (Token Family Compromised)

    Note over Client,Server: Legitimate client attempts next normal refresh
    Client->>Server: POST /auth/refresh {"refresh_token": "RT2"}
    Server->>DB: Query RT2 -> Found: is_revoked == TRUE (revoked with family)
    Server-->>Client: HTTP 401 Unauthorized -> Forces complete re-login
```

---

## 4. Single-Use Mobile Companion Pairing Protocol

Pairing an Android Companion device avoids transferring raw user passwords to the mobile device:

1. **Code Generation:**
   - The owner clicks "Pair New Companion" on the web dashboard.
   - The server generates a cryptographically secure 6-digit numerical code (`secrets.randbelow(1000000)`).
   - The code is hashed using SHA-256 and stored in `pairing_codes` with an exact 5-minute TTL (`expires_at = NOW() + 5m`).
2. **Device Submission:**
   - The Android companion presents the code along with its hardware fingerprint (`Build.MANUFACTURER + Build.MODEL + ANDROID_ID`).
3. **Atomic Consumption:**
   - The backend looks up the code hash where `is_consumed == false` and `expires_at > NOW()`.
   - In a single atomic transaction, `is_consumed` is set to `true`, the `Device` record is created, and a scoped `device` token is returned.
4. **Anti-Replay Defense:**
   - Any second attempt to redeem the same code fails immediately with `400 Bad Request`.
