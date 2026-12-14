from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Device
from app.schemas.device import DevicePairResponse, DeviceRegisterRequest, DeviceOut
from app.authentication.auth_service import generate_device_pairing_code, redeem_pairing_code
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/devices", tags=["Devices & Pairing"])

@router.post("/pair", response_model=DevicePairResponse)
def initiate_pairing(
    actor: CurrentActor = Depends(require_permission("devices:manage")),
    db: Session = Depends(get_db)
):
    """
    Owner initiates secure device pairing.
    Generates a cryptographically random single-use 6-digit code valid for 5 minutes.
    """
    code, expires_at = generate_device_pairing_code(db, actor.user_id)
    return {
        "pairing_code": code,
        "expires_at": expires_at,
        "qr_payload": f"focusagent://pair?code={code}&user={actor.user_id}"
    }

@router.post("/register")
def register_companion_device(
    payload: DeviceRegisterRequest,
    db: Session = Depends(get_db)
):
    """
    Android Companion submits single-use pairing code and hardware fingerprint.
    Validates and consumes code, registers device, and returns scoped JWT device token.
    """
    try:
        device, device_token = redeem_pairing_code(
            db=db,
            raw_code=payload.pairing_code,
            device_fingerprint=payload.device_fingerprint,
            device_name=payload.device_name,
            model=payload.model,
            android_version=payload.android_version
        )
        return {
            "success": True,
            "device_id": device.id,
            "device_name": device.device_name,
            "device_token": device_token,
            "token_type": "bearer"
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("", response_model=List[DeviceOut])
def list_paired_devices(
    include_revoked: bool = False,
    actor: CurrentActor = Depends(require_permission("devices:manage")),
    db: Session = Depends(get_db)
):
    """Owner lists active paired devices (or all if include_revoked=True)."""
    query = db.query(Device).filter(Device.user_id == actor.user_id)
    if not include_revoked:
        query = query.filter(Device.is_active == True)
    return query.all()

@router.delete("/{device_id}")
def revoke_device(
    device_id: str,
    actor: CurrentActor = Depends(require_permission("devices:manage")),
    db: Session = Depends(get_db)
):
    """Owner revokes access for an Android companion device."""
    device = db.query(Device).filter(Device.id == device_id, Device.user_id == actor.user_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")

    device.is_active = False
    db.commit()
    return {"success": True, "message": f"Device '{device.device_name}' revoked successfully."}
