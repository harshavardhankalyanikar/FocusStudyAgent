import csv
import io
import json
import uuid
import pytest
from datetime import date, datetime, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.models import (
    User,
    Device,
    Role,
    UserRole,
    ApplicationCatalog,
    AppClassification,
    UsageRecord,
    StudyResource,
    StudySession,
    AgentDecision,
    LookerConfig,
)
from app.authentication.hasher import hash_password
from app.authentication.token_service import create_access_token

client = TestClient(app)


@pytest.fixture(scope="module")
def looker_test_context():
    init_db()
    db = SessionLocal()
    username = f"looker_tester_{uuid.uuid4().hex[:8]}"
    user = User(
        username=username,
        email=f"{username}@focusstudy.com",
        hashed_password=hash_password("LookerTestPass123!"),
        is_active=True,
    )
    db.add(user)
    db.flush()

    owner_role = db.query(Role).filter(Role.name == "OWNER").first()
    db.add(UserRole(user_id=user.id, role_id=owner_role.id))

    device = Device(
        user_id=user.id,
        device_name="Looker Pixel Companion",
        device_fingerprint=f"fp_{uuid.uuid4().hex}",
        model="Pixel 8",
        android_version="14",
        is_active=True,
    )
    db.add(device)
    db.flush()

    pkg = "com.instagram.android"
    if not db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == pkg).first():
        db.add(ApplicationCatalog(package_name=pkg, app_name="Instagram", default_category="Social Media"))
        db.flush()

    db.add(
        AppClassification(
            user_id=user.id,
            package_name=pkg,
            classification="DISTRACTING",
            daily_limit_minutes=30,
        )
    )
    db.add(
        UsageRecord(
            device_id=device.id,
            package_name=pkg,
            usage_date=date.today(),
            duration_seconds=2700,
            session_count=6,
        )
    )

    res = StudyResource(
        user_id=user.id,
        name="=SUM(1,2) Safe CSV Resource",
        url="https://leetcode.com/studyplan/leetcode-75/",
        category="LeetCode",
        subject="Algorithms",
        priority=5,
        is_enabled=True,
    )
    db.add(res)
    db.flush()

    db.add(
        StudySession(
            user_id=user.id,
            device_id=device.id,
            resource_id=res.id,
            subject="=CMD() Formulas",
            start_time=datetime.now(timezone.utc).replace(tzinfo=None),
            duration_minutes=45,
            is_completed=True,
        )
    )
    db.add(
        AgentDecision(
            user_id=user.id,
            device_id=device.id,
            package_name=pkg,
            action="INTERRUPT",
            explanation="Daily limit exceeded during focus verification.",
            rule_triggered="DailyUsageThresholdRule",
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        )
    )
    db.commit()

    owner_token = create_access_token(
        data={"sub": user.id, "role": "OWNER", "token_type": "user", "username": username}
    )
    device_token = create_access_token(
        data={"sub": user.id, "role": "DEVICE", "token_type": "device", "device_id": device.id}
    )
    ctx = {
        "user_id": user.id,
        "owner_headers": {"Authorization": f"Bearer {owner_token}"},
        "device_headers": {"Authorization": f"Bearer {device_token}"},
    }
    yield ctx

    # Cleanup
    db.query(LookerConfig).filter(LookerConfig.user_id == user.id).delete()
    db.query(User).filter(User.id == user.id).delete()
    db.commit()
    db.close()


def test_lookml_project_endpoint_returns_valid_lkml_files(looker_test_context):
    res = client.get("/reports/looker/lookml", headers=looker_test_context["owner_headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["project_name"] == "focus_study_agent"
    assert data["model_name"] == "focus_study_agent.model.lkml"

    paths = [f["path"] for f in data["files"]]
    assert "manifest.lkml" in paths
    assert "models/focus_study_agent.model.lkml" in paths
    assert "views/usage_records.view.lkml" in paths
    assert "views/agent_decisions.view.lkml" in paths
    assert "dashboards/focus_overview.dashboard.lookml" in paths


def test_looker_summary_explores(looker_test_context):
    headers = looker_test_context["owner_headers"]

    # 1. usage_records explore
    r1 = client.get("/reports/looker/summary?explore=usage_records&days=30", headers=headers)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["explore"] == "usage_records"
    assert d1["row_count"] >= 1
    assert d1["kpi_summary"]["total_distracting_minutes"] >= 45
    assert d1["kpi_summary"]["total_interventions"] >= 1

    # 2. agent_decisions explore
    r2 = client.get("/reports/looker/summary?explore=agent_decisions&days=30", headers=headers)
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["explore"] == "agent_decisions"
    assert d2["rows"][0]["agent_decisions.action"] == "INTERRUPT"

    # 3. study_sessions explore
    r3 = client.get("/reports/looker/summary?explore=study_sessions&days=30", headers=headers)
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["explore"] == "study_sessions"
    assert d3["row_count"] >= 1


def test_looker_csv_and_json_export_sanitization(looker_test_context):
    headers = looker_test_context["owner_headers"]

    csv_res = client.get("/reports/looker/export?explore=study_sessions&format=csv&days=30", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    rows = list(csv.reader(io.StringIO(csv_res.text)))
    assert len(rows) >= 2
    # Formula prefix characters must be neutralized with leading single quote
    assert rows[1][1].startswith("'=")
    assert rows[1][2].startswith("'=")

    json_res = client.get("/reports/looker/export?explore=usage_records&format=json&days=30", headers=headers)
    assert json_res.status_code == 200
    payload = json.loads(json_res.text)
    assert payload["model"] == "focus_study_agent"
    assert payload["explore"] == "usage_records"
    assert len(payload["rows"]) >= 1


def test_looker_config_validation_and_persistence(looker_test_context):
    headers = looker_test_context["owner_headers"]

    # Reject non-Looker or insecure URL
    bad_res = client.put(
        "/reports/looker/config",
        json={"embed_url": "javascript:alert(1)"},
        headers=headers,
    )
    assert bad_res.status_code == 422

    bad_domain = client.put(
        "/reports/looker/config",
        json={"embed_url": "https://evil.example.com/embed"},
        headers=headers,
    )
    assert bad_domain.status_code == 422

    # Accept valid HTTPS Looker Studio URL
    ok_res = client.put(
        "/reports/looker/config",
        json={
            "instance_url": "https://focus.looker.com",
            "embed_url": "https://lookerstudio.google.com/embed/reporting/sample-id",
        },
        headers=headers,
    )
    assert ok_res.status_code == 200
    cfg = ok_res.json()
    assert cfg["is_configured"] is True
    assert cfg["instance_url"] == "https://focus.looker.com"

    # Device role cannot read reports
    dev_res = client.get("/reports/looker/summary", headers=looker_test_context["device_headers"])
    assert dev_res.status_code == 403
