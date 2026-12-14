from pydantic import BaseModel, Field, HttpUrl, ConfigDict
from typing import Optional, List
from datetime import datetime

class StudyResourceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    url: str
    category: str = "Website"
    subject: str = Field(..., min_length=1, max_length=64)
    priority: int = Field(3, ge=1, le=5)
    is_enabled: bool = True

class StudyResourceUpdate(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None
    category: Optional[str] = None
    subject: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1, le=5)
    is_enabled: Optional[bool] = None

class StudyResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    url: str
    category: str
    subject: str
    priority: int
    is_enabled: bool
    created_at: datetime

class StudyScheduleCreate(BaseModel):
    subject: str = Field(..., min_length=1, max_length=128)
    start_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")
    end_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")
    break_interval_minutes: int = Field(10, ge=0, le=120)
    days_of_week: List[str] = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    is_active: bool = True

class StudyScheduleUpdate(BaseModel):
    subject: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    break_interval_minutes: Optional[int] = None
    days_of_week: Optional[List[str]] = None
    is_active: Optional[bool] = None

class StudyScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject: str
    start_time: str
    end_time: str
    break_interval_minutes: int
    days_of_week: List[str]
    is_active: bool
    created_at: datetime

class StudySessionStart(BaseModel):
    subject: str = "General Focus"
    resource_id: Optional[str] = None

class StudySessionEnd(BaseModel):
    session_id: str
    notes: Optional[str] = None

class StudySessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_minutes: int
    is_completed: bool
