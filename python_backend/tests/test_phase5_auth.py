import pytest
from fastapi.testclient import TestClient

from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.authentication.hasher import hash_password, verify_password, hash_token
from app.models import User, Device, RefreshToken, PairingCode
from app.main import app

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    db = SessionLocal()
    # Clean up any leftover test user records from prior runs
    test_users = db.query(User).filter(User.username.in_(["alice_owner", "bob_owner"])).all()
    for u in test_users:
        db.delete(u)
    db.commit()
    db.close()
    yield
    db = SessionLocal()
    test_users = db.query(User).filter(User.username.in_(["alice_owner", "bob_owner"])).all()
    for u in test_users:
        db.delete(u)
    db.commit()
    db.close()

def test_argon2id_hashing_and_verification():
    raw_pwd = "SuperSecretPassword#2026"
    hashed = hash_password(raw_pwd)
    
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw_pwd, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    # Test token hashing
    token = "abcdef123456"
    thash = hash_token(token)
    assert len(thash) == 64
    assert thash == hash_token(token)

def test_user_registration_and_duplicate_prevention():
    with TestClient(app) as client:
        # 1. Register owner
        res = client.post("/auth/register", json={
            "username": "alice_owner",
            "email": "alice@focusagent.com",
            "password": "SecurePassword123!"
        })
        assert res.status_code == 201
        data = res.json()
        assert data["username"] == "alice_owner"
        assert data["email"] == "alice@focusagent.com"
        assert "hashed_password" not in data

        # 2. Duplicate registration attempt
        res_dup = client.post("/auth/register", json={
            "username": "alice_owner",
            "email": "another@focusagent.com",
            "password": "SecurePassword123!"
        })
        assert res_dup.status_code == 400
        assert "Username is already taken" in res_dup.json()["detail"]

def test_user_login_and_token_issuance():
    with TestClient(app) as client:
        # Valid login
        res = client.post("/auth/login", json={
            "username": "alice_owner",
            "password": "SecurePassword123!"
        })
        assert res.status_code == 200
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["role"] == "OWNER"

        # Invalid login
        res_bad = client.post("/auth/login", json={
            "username": "alice_owner",
            "password": "IncorrectPassword"
        })
        assert res_bad.status_code == 401

def test_refresh_token_rotation_and_reuse_detection():
    with TestClient(app) as client:
        # Login to get initial tokens
        res_login = client.post("/auth/login", json={
            "username": "alice_owner",
            "password": "SecurePassword123!"
        })
        init_tokens = res_login.json()
        refresh_token_1 = init_tokens["refresh_token"]

        # First refresh: valid rotation
        res_refresh = client.post("/auth/refresh", json={
            "refresh_token": refresh_token_1
        })
        assert res_refresh.status_code == 200
        rotated_tokens = res_refresh.json()
        refresh_token_2 = rotated_tokens["refresh_token"]
        assert refresh_token_2 != refresh_token_1

        # Replay attack: try to use refresh_token_1 again!
        res_replay = client.post("/auth/refresh", json={
            "refresh_token": refresh_token_1
        })
        assert res_replay.status_code == 401
        assert "Compromised session detected" in res_replay.json()["detail"]

        # Verify that family revocation invalidated refresh_token_2 as well
        res_family_check = client.post("/auth/refresh", json={
            "refresh_token": refresh_token_2
        })
        assert res_family_check.status_code == 401

def test_device_pairing_and_replay_prevention():
    with TestClient(app) as client:
        # 1. Login owner
        res_login = client.post("/auth/login", json={
            "username": "alice_owner",
            "password": "SecurePassword123!"
        })
        owner_token = res_login.json()["access_token"]
        auth_header = {"Authorization": f"Bearer {owner_token}"}

        # 2. Owner initiates pairing
        res_pair = client.post("/devices/pair", headers=auth_header)
        assert res_pair.status_code == 200
        pair_data = res_pair.json()
        code = pair_data["pairing_code"]
        assert len(code) == 6
        assert code.isdigit()

        # 3. Companion registers with pairing code
        fingerprint = "hw_fp_samsung_galaxy_s24_xyz_987"
        res_reg = client.post("/devices/register", json={
            "pairing_code": code,
            "device_name": "Galaxy S24 Ultra",
            "device_fingerprint": fingerprint,
            "model": "SM-S928B",
            "android_version": "14"
        })
        assert res_reg.status_code == 200
        reg_data = res_reg.json()
        assert reg_data["success"] is True
        assert "device_token" in reg_data
        device_id = reg_data["device_id"]
        device_token = reg_data["device_token"]

        # 4. Replay attack: Attempt to reuse the pairing code
        res_replay = client.post("/devices/register", json={
            "pairing_code": code,
            "device_name": "Rogue Device",
            "device_fingerprint": "hw_fp_rogue_device_666"
        })
        assert res_replay.status_code == 400
        assert "already been consumed" in res_replay.json()["detail"]

        # 5. Device lists devices? Device role should be forbidden from calling owner devices:manage endpoint
        res_dev_forbidden = client.get("/devices", headers={"Authorization": f"Bearer {device_token}"})
        assert res_dev_forbidden.status_code == 403

        # 6. Owner lists devices
        res_owner_list = client.get("/devices", headers=auth_header)
        assert res_owner_list.status_code == 200
        devices = res_owner_list.json()
        assert any(d["id"] == device_id for d in devices)

        # 7. Owner revokes device
        res_revoke = client.delete(f"/devices/{device_id}", headers=auth_header)
        assert res_revoke.status_code == 200

        # 8. Revoked device attempts to make a request
        res_revoked_check = client.get("/devices", headers={"Authorization": f"Bearer {device_token}"})
        assert res_revoked_check.status_code == 401
        assert "revoked" in res_revoked_check.json()["detail"]

def test_password_change_and_logout_revocation():
    with TestClient(app) as client:
        # Register a fresh user
        client.post("/auth/register", json={
            "username": "bob_owner",
            "email": "bob@focusagent.com",
            "password": "InitialPassword123!"
        })

        # Login
        res_login = client.post("/auth/login", json={
            "username": "bob_owner",
            "password": "InitialPassword123!"
        })
        tokens = res_login.json()
        token = tokens["access_token"]
        refresh = tokens["refresh_token"]

        # Change password
        res_chg = client.post("/auth/change-password",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "old_password": "InitialPassword123!",
                "new_password": "NewSecurePassword456!"
            }
        )
        assert res_chg.status_code == 200

        # Old password login fails
        res_old_login = client.post("/auth/login", json={
            "username": "bob_owner",
            "password": "InitialPassword123!"
        })
        assert res_old_login.status_code == 401

        # New password login succeeds
        res_new_login = client.post("/auth/login", json={
            "username": "bob_owner",
            "password": "NewSecurePassword456!"
        })
        assert res_new_login.status_code == 200
        new_tokens = res_new_login.json()

        # Logout
        res_logout = client.post("/auth/logout", headers={"Authorization": f"Bearer {new_tokens['access_token']}"})
        assert res_logout.status_code == 200

        # Refresh with token prior to logout fails
        res_ref_after_logout = client.post("/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
        assert res_ref_after_logout.status_code == 401
