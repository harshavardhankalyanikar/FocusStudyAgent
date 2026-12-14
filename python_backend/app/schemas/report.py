from datetime import date, datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field, field_validator


class AppBreakdownItem(BaseModel):
    package_name: str
    name: str
    classification: str
    usage_minutes: int


class DailyReportOut(BaseModel):
    date: date
    total_usage_minutes: int
    distracting_usage_minutes: int
    study_time_minutes: int
    interruption_count: int
    goal_completion_percentage: int
    applications_breakdown: List[AppBreakdownItem]


class WeeklyReportOut(BaseModel):
    days: List[str]
    study_hours: List[float]
    distracting_hours: List[float]
    weekly_goal_completion: int


ALLOWED_LOOKER_SUFFIXES = (".looker.com", "lookerstudio.google.com", "datastudio.google.com")


def _validate_looker_url(value: Optional[str]) -> Optional[str]:
    """Allow only empty values or HTTPS URLs hosted on official Looker domains."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Looker URLs must use https:// and include a valid hostname.")
    host = parsed.hostname.lower()
    if not (host == "looker.com" or any(host.endswith(suffix) for suffix in ALLOWED_LOOKER_SUFFIXES)):
        raise ValueError("Host must belong to looker.com, lookerstudio.google.com, or datastudio.google.com.")
    return cleaned


class LookerConfigUpdate(BaseModel):
    instance_url: Optional[str] = Field(None, max_length=512)
    embed_url: Optional[str] = Field(None, max_length=512)

    @field_validator("instance_url", "embed_url")
    @classmethod
    def check_looker_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_looker_url(v)


class LookerConfigOut(BaseModel):
    instance_url: Optional[str] = None
    embed_url: Optional[str] = None
    is_configured: bool = False
    updated_at: Optional[datetime] = None


class LookerFieldOut(BaseModel):
    name: str
    label: str
    field_type: str  # dimension | measure


class LookerExploreSummaryOut(BaseModel):
    model: str
    explore: str
    available_explores: List[Dict[str, str]]
    kpi_summary: Dict[str, Any]
    fields: List[LookerFieldOut]
    rows: List[Dict[str, Any]]
    row_count: int
    embed_config: LookerConfigOut
    synced_at: datetime


class LookerFileOut(BaseModel):
    name: str
    path: str
    content: str
    lines: int


class LookMLProjectOut(BaseModel):
    project_name: str
    model_name: str
    files: List[LookerFileOut]
