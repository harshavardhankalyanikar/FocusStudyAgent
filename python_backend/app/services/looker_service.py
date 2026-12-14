import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.agent import AgentDecision
from app.models.application import AppClassification, ApplicationCatalog
from app.models.device import Device
from app.models.looker import LookerConfig
from app.models.study import StudyResource, StudySession
from app.models.usage import UsageRecord
from app.schemas.report import (
    LookerConfigOut,
    LookerExploreSummaryOut,
    LookerFieldOut,
    LookerFileOut,
    LookMLProjectOut,
)

LOOKER_PROJECT_DIR = Path(__file__).resolve().parent.parent.parent.parent / "looker"

EXPLORE_CATALOG = [
    {
        "id": "usage_records",
        "label": "Mobile App Usage Telemetry",
        "description": "Foreground usage duration, session frequency, and classification metrics."
    },
    {
        "id": "agent_decisions",
        "label": "AI Agent Interruption Decisions",
        "description": "Deterministic policy evaluations, triggered rules, and executed interruptions."
    },
    {
        "id": "study_sessions",
        "label": "Focus & Study Sessions",
        "description": "Completed deep-work study sessions and educational resource engagement."
    },
]


def _sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet/Looker Studio CSV formula injection characters."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


class LookerService:
    """Provides Looker-aligned Explore datasets, CSV/JSON BI exports, and LookML inspection."""

    @staticmethod
    def get_config(db: Session, user_id: str) -> LookerConfigOut:
        cfg = db.query(LookerConfig).filter(LookerConfig.user_id == user_id).first()
        if not cfg:
            return LookerConfigOut(instance_url=None, embed_url=None, is_configured=False, updated_at=None)
        return LookerConfigOut(
            instance_url=cfg.instance_url,
            embed_url=cfg.embed_url,
            is_configured=bool(cfg.embed_url or cfg.instance_url),
            updated_at=cfg.updated_at,
        )

    @staticmethod
    def update_config(
        db: Session,
        user_id: str,
        instance_url: Optional[str],
        embed_url: Optional[str],
    ) -> LookerConfigOut:
        cfg = db.query(LookerConfig).filter(LookerConfig.user_id == user_id).first()
        if not cfg:
            cfg = LookerConfig(user_id=user_id, instance_url=instance_url, embed_url=embed_url)
            db.add(cfg)
        else:
            cfg.instance_url = instance_url
            cfg.embed_url = embed_url
        db.commit()
        db.refresh(cfg)
        return LookerConfigOut(
            instance_url=cfg.instance_url,
            embed_url=cfg.embed_url,
            is_configured=bool(cfg.embed_url or cfg.instance_url),
            updated_at=cfg.updated_at,
        )

    @staticmethod
    def _build_usage_explore(
        db: Session, user_id: str, cutoff_date: date
    ) -> Tuple[List[LookerFieldOut], List[Dict[str, Any]]]:
        fields = [
            LookerFieldOut(name="usage_records.usage_date", label="Usage Date", field_type="dimension"),
            LookerFieldOut(name="application_catalog.app_name", label="Application", field_type="dimension"),
            LookerFieldOut(name="usage_records.package_name", label="Package Name", field_type="dimension"),
            LookerFieldOut(name="app_classifications.classification", label="Classification", field_type="dimension"),
            LookerFieldOut(name="devices.device_name", label="Device", field_type="dimension"),
            LookerFieldOut(name="usage_records.total_usage_minutes", label="Usage Minutes", field_type="measure"),
            LookerFieldOut(name="usage_records.total_sessions", label="Sessions", field_type="measure"),
        ]

        rows_query = (
            db.query(UsageRecord, Device)
            .join(Device, Device.id == UsageRecord.device_id)
            .filter(Device.user_id == user_id, UsageRecord.usage_date >= cutoff_date)
            .order_by(desc(UsageRecord.usage_date), desc(UsageRecord.duration_seconds))
            .limit(200)
            .all()
        )

        catalog_map = {c.package_name: c.app_name for c in db.query(ApplicationCatalog).all()}
        class_map = {
            c.package_name: c.classification
            for c in db.query(AppClassification).filter(AppClassification.user_id == user_id).all()
        }

        rows: List[Dict[str, Any]] = []
        for rec, dev in rows_query:
            app_name = catalog_map.get(rec.package_name, rec.package_name.split(".")[-1].capitalize())
            classification = class_map.get(rec.package_name, "NEUTRAL")
            rows.append(
                {
                    "usage_records.usage_date": rec.usage_date.isoformat(),
                    "application_catalog.app_name": app_name,
                    "usage_records.package_name": rec.package_name,
                    "app_classifications.classification": classification,
                    "devices.device_name": dev.device_name,
                    "usage_records.total_usage_minutes": round(rec.duration_seconds / 60.0, 1),
                    "usage_records.total_sessions": rec.session_count,
                }
            )
        return fields, rows

    @staticmethod
    def _build_decisions_explore(
        db: Session, user_id: str, cutoff_dt: datetime
    ) -> Tuple[List[LookerFieldOut], List[Dict[str, Any]]]:
        fields = [
            LookerFieldOut(name="agent_decisions.evaluated_time", label="Timestamp (UTC)", field_type="dimension"),
            LookerFieldOut(name="agent_decisions.package_name", label="Target App", field_type="dimension"),
            LookerFieldOut(name="agent_decisions.rule_triggered", label="Rule Triggered", field_type="dimension"),
            LookerFieldOut(name="agent_decisions.action", label="Action", field_type="dimension"),
            LookerFieldOut(name="agent_decisions.explanation", label="Policy Reason", field_type="dimension"),
        ]

        decisions = (
            db.query(AgentDecision)
            .filter(AgentDecision.user_id == user_id, AgentDecision.timestamp >= cutoff_dt)
            .order_by(desc(AgentDecision.timestamp))
            .limit(200)
            .all()
        )

        rows: List[Dict[str, Any]] = []
        for dec in decisions:
            rows.append(
                {
                    "agent_decisions.evaluated_time": dec.timestamp.isoformat(),
                    "agent_decisions.package_name": dec.package_name or "system",
                    "agent_decisions.rule_triggered": dec.rule_triggered or "PolicyEngine",
                    "agent_decisions.action": dec.action,
                    "agent_decisions.explanation": dec.explanation,
                }
            )
        return fields, rows

    @staticmethod
    def _build_sessions_explore(
        db: Session, user_id: str, cutoff_dt: datetime
    ) -> Tuple[List[LookerFieldOut], List[Dict[str, Any]]]:
        fields = [
            LookerFieldOut(name="study_sessions.started_time", label="Started (UTC)", field_type="dimension"),
            LookerFieldOut(name="study_sessions.subject", label="Subject", field_type="dimension"),
            LookerFieldOut(name="study_resources.name", label="Resource", field_type="dimension"),
            LookerFieldOut(name="study_sessions.is_completed", label="Completed", field_type="dimension"),
            LookerFieldOut(name="study_sessions.total_study_minutes", label="Duration (Mins)", field_type="measure"),
        ]

        sessions = (
            db.query(StudySession)
            .filter(StudySession.user_id == user_id, StudySession.start_time >= cutoff_dt)
            .order_by(desc(StudySession.start_time))
            .limit(200)
            .all()
        )
        res_map = {
            r.id: r.name for r in db.query(StudyResource).filter(StudyResource.user_id == user_id).all()
        }

        rows: List[Dict[str, Any]] = []
        for s in sessions:
            rows.append(
                {
                    "study_sessions.started_time": s.start_time.isoformat(),
                    "study_sessions.subject": s.subject,
                    "study_resources.name": res_map.get(s.resource_id, "Self-Guided Focus"),
                    "study_sessions.is_completed": "Yes" if s.is_completed else "In Progress",
                    "study_sessions.total_study_minutes": s.duration_minutes,
                }
            )
        return fields, rows

    @staticmethod
    def _compute_kpi_summary(db: Session, user_id: str, cutoff_date: date, cutoff_dt: datetime) -> Dict[str, Any]:
        usage_rows = (
            db.query(UsageRecord)
            .join(Device, Device.id == UsageRecord.device_id)
            .filter(Device.user_id == user_id, UsageRecord.usage_date >= cutoff_date)
            .all()
        )
        class_map = {
            c.package_name: c.classification
            for c in db.query(AppClassification).filter(AppClassification.user_id == user_id).all()
        }

        educational_secs = 0
        distracting_secs = 0
        for rec in usage_rows:
            cls = class_map.get(rec.package_name, "NEUTRAL")
            if cls == "EDUCATIONAL":
                educational_secs += rec.duration_seconds
            elif cls == "DISTRACTING":
                distracting_secs += rec.duration_seconds

        session_mins = sum(
            s.duration_minutes
            for s in db.query(StudySession)
            .filter(StudySession.user_id == user_id, StudySession.start_time >= cutoff_dt)
            .all()
        )

        study_mins = round(educational_secs / 60.0) + session_mins
        distracting_mins = round(distracting_secs / 60.0)
        total_tracked = study_mins + distracting_mins
        focus_ratio = round((study_mins * 100.0) / total_tracked, 1) if total_tracked > 0 else 0.0

        interventions = (
            db.query(AgentDecision)
            .filter(
                AgentDecision.user_id == user_id,
                AgentDecision.action != "ALLOW",
                AgentDecision.timestamp >= cutoff_dt,
            )
            .count()
        )
        active_devices = db.query(Device).filter(Device.user_id == user_id, Device.is_active == True).count()

        return {
            "total_study_minutes": study_mins,
            "total_distracting_minutes": distracting_mins,
            "total_interventions": interventions,
            "focus_ratio_pct": focus_ratio,
            "active_devices": active_devices,
        }

    @staticmethod
    def get_explore_summary(
        db: Session, user_id: str, explore: str = "usage_records", days: int = 30
    ) -> LookerExploreSummaryOut:
        valid_explores = {e["id"] for e in EXPLORE_CATALOG}
        selected = explore if explore in valid_explores else "usage_records"

        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        cutoff_date = date.today() - timedelta(days=days)
        cutoff_dt = now_utc - timedelta(days=days)

        if selected == "agent_decisions":
            fields, rows = LookerService._build_decisions_explore(db, user_id, cutoff_dt)
        elif selected == "study_sessions":
            fields, rows = LookerService._build_sessions_explore(db, user_id, cutoff_dt)
        else:
            fields, rows = LookerService._build_usage_explore(db, user_id, cutoff_date)

        kpi_summary = LookerService._compute_kpi_summary(db, user_id, cutoff_date, cutoff_dt)
        embed_config = LookerService.get_config(db, user_id)

        return LookerExploreSummaryOut(
            model="focus_study_agent",
            explore=selected,
            available_explores=EXPLORE_CATALOG,
            kpi_summary=kpi_summary,
            fields=fields,
            rows=rows,
            row_count=len(rows),
            embed_config=embed_config,
            synced_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def export_dataset(
        db: Session, user_id: str, explore: str = "usage_records", export_format: str = "csv", days: int = 30
    ) -> Tuple[str, str, str]:
        """Returns (payload_text, media_type, filename)."""
        summary = LookerService.get_explore_summary(db, user_id, explore=explore, days=days)
        safe_explore = summary.explore

        if export_format == "json":
            payload = json.dumps(
                {
                    "model": summary.model,
                    "explore": safe_explore,
                    "synced_at": summary.synced_at.isoformat(),
                    "kpi_summary": summary.kpi_summary,
                    "fields": [f.model_dump() for f in summary.fields],
                    "rows": summary.rows,
                },
                indent=2,
            )
            return payload, "application/json", f"focus_study_agent_{safe_explore}.json"

        output = io.StringIO()
        field_names = [f.name for f in summary.fields]
        writer = csv.writer(output)
        writer.writerow([f.label for f in summary.fields])
        for row in summary.rows:
            writer.writerow([_sanitize_csv_cell(row.get(name, "")) for name in field_names])
        return output.getvalue(), "text/csv; charset=utf-8", f"focus_study_agent_{safe_explore}.csv"

    @staticmethod
    def get_lookml_project() -> LookMLProjectOut:
        files: List[LookerFileOut] = []
        if LOOKER_PROJECT_DIR.is_dir():
            for path in sorted(LOOKER_PROJECT_DIR.rglob("*.lkml")) + sorted(
                LOOKER_PROJECT_DIR.rglob("*.lookml")
            ):
                if path.is_file():
                    content = path.read_text(encoding="utf-8")
                    rel_path = path.relative_to(LOOKER_PROJECT_DIR).as_posix()
                    files.append(
                        LookerFileOut(
                            name=path.name,
                            path=rel_path,
                            content=content,
                            lines=len(content.splitlines()),
                        )
                    )
        return LookMLProjectOut(
            project_name="focus_study_agent",
            model_name="focus_study_agent.model.lkml",
            files=files,
        )
