from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database.session import get_db
from app.models import AgentDecision, AgentAction, Device
from app.schemas.agent import (
    AgentStatusOut,
    AgentControlRequest,
    AgentEvaluateRequest,
    AgentDecisionOut,
    AgentActionAcknowledge
)
from app.agent.agent_brain import AgentBrain
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/agent", tags=["AI Agent & Policy Engine"])

@router.get("/status", response_model=AgentStatusOut)
def get_agent_status(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Retrieve live status, active restrictions, and permissions for the AI agent."""
    telemetry = AgentBrain.get_telemetry(db, actor.user_id)
    return telemetry

@router.post("/control")
def control_agent(
    payload: AgentControlRequest,
    actor: CurrentActor = Depends(require_permission("settings:manage"))
):
    """Start, Pause, or Stop the autonomous agent."""
    AgentBrain.set_status(payload.action)
    return {"success": True, "new_status": AgentBrain.get_status()}

@router.post("/evaluate")
def evaluate_current_policy(
    payload: AgentEvaluateRequest,
    actor: CurrentActor = Depends(require_permission("agent:evaluate")),
    db: Session = Depends(get_db)
):
    """
    Triggers an immediate perception-action cycle for the agent.
    If called by DEVICE, uses the device's registered ID.
    If called by OWNER, targets their primary device or a general evaluation.
    """
    device_id = payload.device_id
    if actor.actor_type == "DEVICE":
        device_id = actor.device_id
    elif not device_id:
        # Pick primary device for owner if available
        first_dev = db.query(Device).filter(Device.user_id == actor.user_id, Device.is_active == True).first()
        device_id = first_dev.id if first_dev else None

    # Use explicitly requested package, current monitored package, or default to Instagram
    target_package = payload.package_name or AgentBrain._current_monitored_pkg or "com.instagram.android"

    result = AgentBrain.process_observation(
        db=db,
        user_id=actor.user_id,
        package_name=target_package,
        device_id=device_id,
        force_reevaluation=payload.force_reevaluation
    )
    return result

@router.get("/decisions", response_model=List[AgentDecisionOut])
def list_recent_decisions(
    limit: int = 20,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Returns the historical audit trail of agent decisions and policy evaluations."""
    decisions = db.query(AgentDecision).filter(
        AgentDecision.user_id == actor.user_id
    ).order_by(desc(AgentDecision.timestamp)).limit(limit).all()

    results = []
    for d in decisions:
        # Check if an action was executed for this decision
        has_executed_action = any(a.status == "EXECUTED" for a in d.actions)
        results.append(AgentDecisionOut(
            id=d.id,
            timestamp=d.timestamp,
            package_name=d.package_name,
            application_name=d.package_name.split(".")[-1].capitalize() if d.package_name else "System",
            action=d.action,
            explanation=d.explanation,
            rule_triggered=d.rule_triggered,
            executed=has_executed_action
        ))
    return results

@router.post("/actions/{action_id}/acknowledge")
def acknowledge_action_execution(
    action_id: str,
    payload: AgentActionAcknowledge,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """
    Android Companion acknowledges execution of an interruption or launch command.
    Marks the action status as EXECUTED or FAILED.
    """
    action = db.query(AgentAction).filter(AgentAction.id == action_id).first()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action not found.")

    action.status = payload.status
    action.executed_at = payload.executed_at or datetime.now(timezone.utc)
    db.commit()
    return {"success": True, "action_id": action.id, "status": action.status}
