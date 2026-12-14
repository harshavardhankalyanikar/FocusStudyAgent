import json
import uuid
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import AgentAction, AgentDecision, StudySession, StudyResource

class InterruptApplicationTool:
    @staticmethod
    def execute(
        db: Session,
        decision: AgentDecision,
        device_id: str,
        package_name: str,
        app_name: str,
        reason: str,
        redirect_url: str,
        resource_name: str
    ) -> AgentAction:
        """
        Generates an interruption command with an educational redirection target
        and a cryptographic idempotency key.
        """
        idempotency_key = f"interrupt_{device_id}_{package_name}_{decision.timestamp.strftime('%Y%m%d%H%M')}"
        
        # Check if an action with this idempotency key already exists
        existing = db.query(AgentAction).filter(AgentAction.idempotency_key == idempotency_key).first()
        if existing:
            return existing

        payload = {
            "command": "INTERRUPT_APP",
            "target_package": package_name,
            "target_app_name": app_name,
            "reason": reason,
            "redirect_url": redirect_url,
            "resource_name": resource_name,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        action = AgentAction(
            decision_id=decision.id,
            device_id=device_id,
            action_type="INTERRUPT",
            payload=json.dumps(payload),
            status="PENDING",
            idempotency_key=idempotency_key
        )
        db.add(action)
        db.commit()
        db.refresh(action)
        return action

class OpenStudyApplicationTool:
    @staticmethod
    def prepare_launch_payload(package_name: str, deep_link_url: Optional[str] = None) -> Dict[str, Any]:
        return {
            "command": "LAUNCH_APP",
            "package_name": package_name,
            "deep_link": deep_link_url
        }

class OpenLearningWebsiteTool:
    @staticmethod
    def prepare_url_payload(url: str, title: str) -> Dict[str, Any]:
        return {
            "command": "LAUNCH_URL",
            "url": url,
            "title": title
        }
