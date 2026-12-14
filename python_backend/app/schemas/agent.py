from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime

class AgentControlRequest(BaseModel):
    action: Literal["START", "PAUSE", "STOP"]

class AgentEvaluateRequest(BaseModel):
    device_id: Optional[str] = None
    package_name: Optional[str] = None
    duration_minutes: Optional[int] = None
    force_reevaluation: bool = False

class AgentActionAcknowledge(BaseModel):
    status: Literal["EXECUTED", "FAILED"]
    error_message: Optional[str] = None
    executed_at: Optional[datetime] = None

class AgentDecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    timestamp: datetime
    package_name: Optional[str]
    application_name: Optional[str]
    action: str
    explanation: str
    rule_triggered: Optional[str]
    executed: bool

class AgentStatusOut(BaseModel):
    status: str # RUNNING, PAUSED, STOPPED
    current_package: Optional[str] = None
    current_app_name: Optional[str] = None
    active_restrictions_count: int = 0
    latest_decision_reason: Optional[str] = None
    last_action: Optional[dict] = None
    permissions: dict
