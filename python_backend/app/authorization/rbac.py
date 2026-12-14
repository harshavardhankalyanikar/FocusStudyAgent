from dataclasses import dataclass
from typing import Optional, Set
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import User, Device, Role, RolePermission
from app.authentication.token_service import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

@dataclass
class CurrentActor:
    actor_type: str        # 'USER', 'DEVICE', 'AGENT'
    user_id: str
    device_id: Optional[str]
    role: str
    permissions: Set[str]

def get_current_actor(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> CurrentActor:
    """
    Extracts and authenticates the actor (Owner, Device, or Agent) from the Bearer JWT token.
    Validates token signature, expiration, active DB status, and fetches assigned permissions.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credential was not provided.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    try:
        payload = decode_token(token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )

    user_id = payload.get("sub")
    role_name = payload.get("role", "OWNER")
    token_type = payload.get("token_type", "access")
    device_id = payload.get("device_id")

    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims.")

    # 1. Device Token Authentication
    if token_type == "device":
        if not device_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Device token missing device_id.")
        device = db.query(Device).filter(Device.id == device_id).first()
        if not device or not device.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Device access has been revoked by the owner."
            )

        # Retrieve permissions for DEVICE role
        perms = get_role_permissions(db, "DEVICE")
        return CurrentActor(
            actor_type="DEVICE",
            user_id=user_id,
            device_id=device_id,
            role="DEVICE",
            permissions=perms
        )

    # 2. User / Owner Token Authentication
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is inactive.")

    perms = get_role_permissions(db, role_name)
    return CurrentActor(
        actor_type="USER",
        user_id=user.id,
        device_id=None,
        role=role_name,
        permissions=perms
    )

def get_role_permissions(db: Session, role_name: str) -> Set[str]:
    """Retrieve the set of permission codes assigned to a role."""
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        return set()
    return {rp.permission.code for rp in role.role_permissions if rp.permission}

def require_role(*allowed_roles: str):
    """Dependency factory enforcing that the authenticated actor has one of the allowed roles."""
    def role_checker(actor: CurrentActor = Depends(get_current_actor)) -> CurrentActor:
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: Requires one of roles {allowed_roles}, but actor has role '{actor.role}'."
            )
        return actor
    return role_checker

def require_permission(permission_code: str):
    """Dependency factory enforcing that the authenticated actor has the required granular permission."""
    def permission_checker(actor: CurrentActor = Depends(get_current_actor)) -> CurrentActor:
        if permission_code not in actor.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: Insufficient permissions. Requires '{permission_code}'."
            )
        return actor
    return permission_checker

def verify_device_ownership(db: Session, device_id: str, actor: CurrentActor) -> Device:
    """Verifies that the actor owns or is the specified device."""
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")

    if actor.actor_type == "DEVICE" and actor.device_id != device_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Device cannot access another device's resources.")
    if actor.actor_type == "USER" and device.user_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this device.")

    return device
