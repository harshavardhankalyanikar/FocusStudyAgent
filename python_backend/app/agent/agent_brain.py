import json
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models import AgentDecision, AgentAction, AuditLog, Device
from app.decision_engine.engine import DecisionEngine
from app.resources.resource_service import ResourceService
from app.agent.tools import InterruptApplicationTool

DEFAULT_FALLBACK_URL = "https://www.youtube.com/@freecodecamp"
DEFAULT_FALLBACK_NAME = "FreeCodeCamp Educational Lessons"

class AgentBrain:
    _state: str = "RUNNING" # RUNNING, PAUSED, STOPPED
    _last_action: Optional[Dict[str, Any]] = None
    _current_monitored_pkg: Optional[str] = None
    _current_app_name: Optional[str] = None

    @classmethod
    def get_status(cls) -> str:
        return cls._state

    @classmethod
    def set_status(cls, new_status: str):
        normalized = (new_status or "").upper()
        if normalized in ["START", "RUNNING"]:
            cls._state = "RUNNING"
        elif normalized in ["PAUSE", "PAUSED"]:
            cls._state = "PAUSED"
        elif normalized in ["STOP", "STOPPED"]:
            cls._state = "STOPPED"

    @classmethod
    def process_observation(
        cls,
        db: Session,
        user_id: str,
        package_name: str,
        device_id: Optional[str] = None,
        force_reevaluation: bool = False
    ) -> Dict[str, Any]:
        """
        Primary Agent Execution Loop:
        Observation -> Evaluation -> Decision -> Tool Action -> Memory Update
        """
        cls._current_monitored_pkg = package_name

        engine = DecisionEngine(db)
        app_name, classification, _ = engine.get_or_create_app_info(user_id, package_name)
        cls._current_app_name = app_name

        # If agent is PAUSED or STOPPED, do not generate active interruption commands
        if cls._state != "RUNNING" and not force_reevaluation:
            return {
                "status": cls._state,
                "action_taken": "NONE",
                "action": "ALLOW",
                "is_restricted": False,
                "action_generated": False,
                "recommended_resource": None,
                "reason": f"Agent is currently {cls._state}. Policy enforcement suspended.",
                "package_name": package_name,
                "application_name": app_name
            }

        # 1. Deterministic Policy Evaluation
        eval_result = engine.evaluate(
            user_id=user_id,
            package_name=package_name,
            device_id=device_id
        )

        # 2. Record Decision
        decision = AgentDecision(
            user_id=user_id,
            device_id=device_id,
            package_name=package_name,
            action=eval_result.action,
            explanation=eval_result.reason,
            rule_triggered=eval_result.rule_name,
            timestamp=datetime.now(timezone.utc)
        )
        db.add(decision)
        db.commit()
        db.refresh(decision)

        # 3. If action is INTERRUPT, execute Tool to generate device action
        action_obj = None
        resource = None
        redirect_url = DEFAULT_FALLBACK_URL
        resource_name = DEFAULT_FALLBACK_NAME

        if eval_result.should_interrupt and device_id:
            # Select best study resource
            resource = ResourceService.select_best_resource(
                db, user_id, preferred_subject=eval_result.preferred_subject
            )
            if resource:
                redirect_url = resource.url
                resource_name = resource.name

            # Generate intervention action command
            action_obj = InterruptApplicationTool.execute(
                db=db,
                decision=decision,
                device_id=device_id,
                package_name=package_name,
                app_name=app_name,
                reason=eval_result.reason,
                redirect_url=redirect_url,
                resource_name=resource_name
            )

            cls._last_action = {
                "type": "INTERRUPT",
                "target_package": package_name,
                "redirect_url": redirect_url,
                "resource_name": resource_name,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        # 4. Audit Log
        db.add(AuditLog(
            user_id=user_id,
            actor_type="AGENT",
            action=f"POLICY_{eval_result.action}",
            resource=package_name,
            details=json.dumps({
                "rule": eval_result.rule_name,
                "reason": eval_result.reason,
                "action_id": action_obj.id if action_obj else None
            })
        ))
        db.commit()

        recommended_resource_obj = None
        if action_obj:
            recommended_resource_obj = {
                "id": resource.id if resource else "fallback_res_id",
                "title": resource_name,
                "url": redirect_url,
                "resource_type": resource.category if resource else "EDUCATION",
                "provider": resource.subject if resource else "FocusStudyAgent"
            }

        return {
            "status": cls._state,
            "decision_id": decision.id,
            "action_taken": eval_result.action,
            "action": eval_result.action,
            "is_restricted": eval_result.should_interrupt,
            "reason": eval_result.reason,
            "rule_triggered": eval_result.rule_name,
            "package_name": package_name,
            "application_name": app_name,
            "action_generated": action_obj is not None,
            "action_id": action_obj.id if action_obj else None,
            "redirect_url": redirect_url if action_obj else None,
            "resource_name": resource_name if action_obj else None,
            "recommended_resource": recommended_resource_obj
        }

    @classmethod
    def get_telemetry(cls, db: Session, user_id: str) -> Dict[str, Any]:
        """Returns live telemetry for the dashboard and agent status UI."""
        # Active restrictions count
        from app.models import Restriction, AppClassification
        restr_count = db.query(Restriction).filter(
            Restriction.user_id == user_id,
            Restriction.is_enabled == True
        ).count()

        # Add count of apps with daily limit > 0
        limit_count = db.query(AppClassification).filter(
            AppClassification.user_id == user_id,
            AppClassification.classification == "DISTRACTING",
            AppClassification.daily_limit_minutes > 0
        ).count()

        # Latest decision
        latest_decision = db.query(AgentDecision).filter(
            AgentDecision.user_id == user_id
        ).order_by(desc(AgentDecision.timestamp)).first()

        return {
            "status": cls._state,
            "current_package": cls._current_monitored_pkg,
            "current_app_name": cls._current_app_name,
            "active_restrictions_count": restr_count + limit_count,
            "latest_decision_reason": latest_decision.explanation if latest_decision else "System monitoring active.",
            "last_action": cls._last_action,
            "permissions": {
                "usage_access": True,
                "accessibility_service": True,
                "system_alert_window": True
            }
        }
