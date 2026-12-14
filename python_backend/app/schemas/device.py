from pydantic import BaseModel, Field, ConfigDict
from typing import Optional
from datetime import datetime

class DevicePairResponse(BaseModel):
    pairing_code: str
    expires_at: datetime
    qr_payload: str

class DeviceRegisterRequest(BaseModel):
    pairing_code: str = Field(..., min_length=6, max_length=6)
    device_name: str = "Android Device"
    device_fingerprint: str
    model: Optional[str] = None
    android_version: Optional[str] = None

class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    device_name: str
    model: Optional[str] = None
    android_version: Optional[str] = None
    is_active: bool
    registered_at: datetime
    last_seen_at: datetime
