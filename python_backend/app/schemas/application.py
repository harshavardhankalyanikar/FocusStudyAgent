from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime

class AppClassificationUpdate(BaseModel):
    classification: Optional[Literal["DISTRACTING", "EDUCATIONAL", "UNRESTRICTED"]] = None
    daily_limit_minutes: Optional[int] = Field(None, ge=0, le=1440)
    is_monitored: Optional[bool] = None

class ApplicationItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    package_name: str
    name: str
    classification: str
    daily_limit_minutes: int
    usage_today_minutes: int
    is_monitored: bool
    updated_at: datetime
