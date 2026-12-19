from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class UsageReportItem(BaseModel):
    package_name: str
    app_name: Optional[str] = None
    duration_seconds: int = Field(..., ge=0)
    session_count: int = Field(1, ge=1)
    timestamp: datetime
    usage_date: Optional[date] = None


class UsageIngestRequest(BaseModel):
    events: List[UsageReportItem]

    @model_validator(mode="before")
    @classmethod
    def normalize_android_payload(cls, data: Any) -> Any:
        """Accept both canonical `events` (duration_seconds) and mobile `entries` (duration_minutes)."""
        if not isinstance(data, dict) or "events" in data:
            return data

        raw_entries = data.get("entries")
        if not isinstance(raw_entries, list):
            return data

        default_ts = data.get("timestamp") or datetime.now(timezone.utc).isoformat()
        normalized: List[Dict[str, Any]] = []
        for entry in raw_entries:
            if not isinstance(entry, dict):
                continue
            secs = entry.get("duration_seconds")
            if secs is None:
                mins = entry.get("duration_minutes", 0)
                secs = max(0, int(mins) * 60)
            sessions = entry.get("session_count")
            if sessions is None:
                sessions = entry.get("launch_count", 1)
            normalized.append(
                {
                    "package_name": entry.get("package_name", ""),
                    "app_name": entry.get("app_name") or entry.get("app_label"),
                    "duration_seconds": max(0, int(secs)),
                    "session_count": max(1, int(sessions or 1)),
                    "timestamp": entry.get("timestamp") or default_ts,
                    "usage_date": entry.get("usage_date") or data.get("usage_date"),
                }
            )
        return {"events": normalized}


class AppUsageSummary(BaseModel):
    package_name: str
    name: str
    classification: str
    usage_minutes: int
    daily_limit_minutes: int


class DailyUsageSummary(BaseModel):
    date: date
    total_usage_minutes: int
    distracting_minutes: int
    educational_minutes: int
    unrestricted_minutes: int
    applications: List[AppUsageSummary]
