from typing import Optional
from sqlalchemy.orm import Session
from datetime import datetime, date

from app.models import ApplicationCatalog, AppClassification, StudyResource
from app.resources.resource_service import ResourceService
from app.decision_engine.rules import (
    PolicyEvaluationResult,
    ActiveStudySessionRule,
    ScheduledStudyBlockRule,
    DailyUsageThresholdRule
)

class DecisionEngine:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_app_info(self, user_id: str, package_name: str) -> tuple[str, str, str]:
        """
        Returns (app_name, classification, default_category).
        If package is not yet classified by the user, defaults based on catalog or 'DISTRACTING'.
        """
        # Check catalog
        catalog = self.db.query(ApplicationCatalog).filter(
            ApplicationCatalog.package_name == package_name
        ).first()

        app_name = catalog.app_name if catalog else package_name.split(".")[-1].capitalize()
        default_cat = catalog.default_category if catalog else "General"

        # Check user classification
        user_class = self.db.query(AppClassification).filter(
            AppClassification.user_id == user_id,
            AppClassification.package_name == package_name
        ).first()

        classification = "DISTRACTING"
        if user_class:
            classification = user_class.classification
        elif catalog and catalog.default_category in ["Education", "Learning"]:
            classification = "EDUCATIONAL"

        return app_name, classification, default_cat

    def evaluate(
        self,
        user_id: str,
        package_name: str,
        device_id: Optional[str] = None,
        current_dt: Optional[datetime] = None,
        today_date: Optional[date] = None
    ) -> PolicyEvaluationResult:
        """
        Executes deterministic policy evaluation for the target package.
        Returns PolicyEvaluationResult specifying whether to interrupt, allow, and why.
        """
        app_name, classification, _ = self.get_or_create_app_info(user_id, package_name)

        # 0. Respect per-app monitoring toggle
        user_class = self.db.query(AppClassification).filter(
            AppClassification.user_id == user_id,
            AppClassification.package_name == package_name
        ).first()
        if user_class and user_class.is_monitored is False:
            return PolicyEvaluationResult(
                should_interrupt=False,
                action="ALLOW",
                reason=f"Monitoring is disabled for '{app_name}'.",
                rule_name="MonitoringDisabledRule",
                package_name=package_name,
                application_name=app_name
            )

        # 1. Unrestricted apps are always allowed
        if classification == "UNRESTRICTED":
            return PolicyEvaluationResult(
                should_interrupt=False,
                action="ALLOW",
                reason=f"Application '{app_name}' is classified as unrestricted.",
                rule_name="UnrestrictedAppRule",
                package_name=package_name,
                application_name=app_name
            )

        # 2. Educational apps are allowed and rewarded
        if classification == "EDUCATIONAL":
            return PolicyEvaluationResult(
                should_interrupt=False,
                action="ALLOW",
                reason=f"Application '{app_name}' is an approved educational resource.",
                rule_name="EducationalAppRule",
                package_name=package_name,
                application_name=app_name
            )

        # 3. For DISTRACTING apps, evaluate rules in priority order:

        # Priority A: Ongoing Active Study Session
        session_result = ActiveStudySessionRule.evaluate(
            self.db, user_id, package_name, classification, app_name
        )
        if session_result:
            return session_result

        # Priority B: Scheduled Focus Hours
        schedule_result = ScheduledStudyBlockRule.evaluate(
            self.db, user_id, package_name, classification, app_name, current_dt
        )
        if schedule_result:
            return schedule_result

        # Priority C: Daily Cumulative Usage Limit Threshold
        threshold_result = DailyUsageThresholdRule.evaluate(
            self.db, user_id, device_id, package_name, classification, app_name, today_date
        )
        if threshold_result:
            return threshold_result

        # Default: Usage within allowable parameters
        return PolicyEvaluationResult(
            should_interrupt=False,
            action="ALLOW",
            reason=f"Application '{app_name}' usage is within permitted limits.",
            rule_name="PermittedUsageRule",
            package_name=package_name,
            application_name=app_name
        )
