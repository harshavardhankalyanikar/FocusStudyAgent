import uuid
from datetime import datetime, timedelta, timezone
from typing import Tuple, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.config.settings import settings
from app.models import User, Role, UserRole, Device, RefreshToken, PairingCode, AuditLog
from app.authentication.hasher import hash_password, verify_password, hash_token
from app.authentication.token_service import (
    create_access_token,
    create_device_token,
    generate_refresh_token_string,
    generate_pairing_code_string
)

def register_owner(db: Session, username: str, email: str, password: str) -> User:
    """Register the primary Owner account and assign the OWNER role."""
    # Check if username exists
    if db.query(User).filter(User.username == username).first():
        raise ValueError("Username is already taken.")
    if db.query(User).filter(User.email == email).first():
        raise ValueError("Email address is already registered.")

    hashed_pwd = hash_password(password)
    user = User(
        username=username,
        email=email,
        hashed_password=hashed_pwd,
        is_active=True
    )
    db.add(user)
    db.flush()

    # Assign OWNER role
    owner_role = db.query(Role).filter(Role.name == "OWNER").first()
    if owner_role:
        db.add(UserRole(user_id=user.id, role_id=owner_role.id))

    # Log audit event
    db.add(AuditLog(
        user_id=user.id,
        actor_type="USER",
        action="USER_REGISTERED",
        resource="users",
        details=f'{{"username": "{username}"}}'
    ))

    db.commit()
    db.refresh(user)
    return user

def authenticate_user(db: Session, username: str, password: str) -> Tuple[User, str]:
    """Verify user credentials and return the user object along with their primary role."""
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise ValueError("Invalid username or password.")
    if not user.is_active:
        raise ValueError("User account is inactive or disabled.")
    if not verify_password(password, user.hashed_password):
        raise ValueError("Invalid username or password.")

    # Retrieve role
    user_role_entry = db.query(UserRole).filter(UserRole.user_id == user.id).first()
    role_name = "OWNER"
    if user_role_entry and user_role_entry.role:
        role_name = user_role_entry.role.name

    return user, role_name

def create_user_tokens(db: Session, user: User, role: str) -> Dict[str, Any]:
    """Issue a new Access Token and Rotated Refresh Token pair."""
    # 1. Access Token
    access_token_payload = {
        "sub": user.id,
        "username": user.username,
        "role": role,
        "token_type": "access"
    }
    access_token = create_access_token(access_token_payload)

    # 2. Refresh Token
    raw_refresh = generate_refresh_token_string()
    token_hash = hash_token(raw_refresh)
    family_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    db_token = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        family_id=family_id,
        is_revoked=False,
        expires_at=expires_at
    )
    db.add(db_token)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "role": role,
        "username": user.username
    }

def rotate_refresh_token(db: Session, raw_refresh_token: str) -> Dict[str, Any]:
    """
    Implements Refresh Token Rotation with Reuse Detection.
    If an already revoked token is used, revokes the entire token family (compromised session).
    """
    token_hash = hash_token(raw_refresh_token)
    stored_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if not stored_token:
        raise ValueError("Invalid refresh token.")

    # Token Reuse Detection: If already revoked, attack suspected!
    if stored_token.is_revoked:
        # Revoke entire token family to protect user
        db.query(RefreshToken).filter(RefreshToken.family_id == stored_token.family_id).update({"is_revoked": True})
        db.commit()
        raise ValueError("Compromised session detected: refresh token reuse. All associated tokens revoked.")

    # Expiration check
    # Make stored_token.expires_at timezone-aware for comparison if it is naive
    exp = stored_token.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        stored_token.is_revoked = True
        db.commit()
        raise ValueError("Refresh token has expired.")

    # Revoke current token
    stored_token.is_revoked = True

    # Issue new token in same family
    user = stored_token.user
    new_raw_refresh = generate_refresh_token_string()
    new_token_hash = hash_token(new_raw_refresh)
    new_expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    new_db_token = RefreshToken(
        user_id=user.id,
        token_hash=new_token_hash,
        family_id=stored_token.family_id,
        is_revoked=False,
        expires_at=new_expires_at
    )
    db.add(new_db_token)

    # Issue new access token
    user_role_entry = db.query(UserRole).filter(UserRole.user_id == user.id).first()
    role_name = user_role_entry.role.name if (user_role_entry and user_role_entry.role) else "OWNER"

    access_token_payload = {
        "sub": user.id,
        "username": user.username,
        "role": role_name,
        "token_type": "access"
    }
    new_access_token = create_access_token(access_token_payload)
    db.commit()

    return {
        "access_token": new_access_token,
        "refresh_token": new_raw_refresh,
        "token_type": "bearer",
        "role": role_name,
        "username": user.username
    }

def revoke_all_user_tokens(db: Session, user_id: str):
    """Revoke all active refresh tokens for a user upon logout."""
    db.query(RefreshToken).filter(RefreshToken.user_id == user_id).update({"is_revoked": True})
    db.commit()

def change_password(db: Session, user_id: str, old_password: str, new_password: str):
    """Verify current password, hash new password with Argon2id, and revoke existing sessions."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise ValueError("User not found.")
    if not verify_password(old_password, user.hashed_password):
        raise ValueError("Incorrect current password.")

    user.hashed_password = hash_password(new_password)
    # Revoke all sessions on password change
    revoke_all_user_tokens(db, user_id)
    db.commit()

def generate_device_pairing_code(db: Session, user_id: str) -> Tuple[str, datetime]:
    """
    Generate a secure single-use 6-digit pairing code that expires in 5 minutes.
    Stored only as a SHA-256 hash.
    """
    raw_code = generate_pairing_code_string(6)
    code_hash = hash_token(raw_code)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.PAIRING_CODE_EXPIRE_MINUTES)

    db_code = PairingCode(
        user_id=user_id,
        code_hash=code_hash,
        expires_at=expires_at,
        is_consumed=False
    )
    db.add(db_code)
    db.commit()

    return raw_code, expires_at

def redeem_pairing_code(
    db: Session,
    raw_code: str,
    device_fingerprint: str,
    device_name: str = "Android Device",
    model: Optional[str] = None,
    android_version: Optional[str] = None
) -> Tuple[Device, str]:
    """
    Validates and consumes a single-use pairing code, registers or updates the device,
    and returns the registered device and a scoped JWT device credential.
    """
    code_hash = hash_token(raw_code)
    stored_code = db.query(PairingCode).filter(PairingCode.code_hash == code_hash).first()

    if not stored_code:
        raise ValueError("Invalid pairing code.")
    if stored_code.is_consumed:
        raise ValueError("Pairing code has already been consumed.")

    # Timezone-safe expiration check
    exp = stored_code.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise ValueError("Pairing code has expired. Please generate a new code.")

    # Consume code immediately to prevent replay
    stored_code.is_consumed = True

    # Register or reactivate device
    device = db.query(Device).filter(Device.device_fingerprint == device_fingerprint).first()
    if device:
        device.user_id = stored_code.user_id
        device.device_name = device_name
        device.model = model
        device.android_version = android_version
        device.is_active = True
        device.last_seen_at = datetime.now(timezone.utc)
    else:
        device = Device(
            user_id=stored_code.user_id,
            device_fingerprint=device_fingerprint,
            device_name=device_name,
            model=model,
            android_version=android_version,
            is_active=True
        )
        db.add(device)

    # Log device pairing audit
    db.add(AuditLog(
        user_id=stored_code.user_id,
        actor_type="DEVICE",
        action="DEVICE_PAIRED",
        resource="devices",
        details=f'{{"device_fingerprint": "{device_fingerprint}", "name": "{device_name}"}}'
    ))

    db.commit()
    db.refresh(device)

    # Issue scoped device token
    device_token = create_device_token(user_id=device.user_id, device_id=device.id)
    return device, device_token
