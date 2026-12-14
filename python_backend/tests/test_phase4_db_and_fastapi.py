import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from fastapi.testclient import TestClient

from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.database.init_db import init_db
from app.models import (
    User, Device, Role, Permission, UserRole, RolePermission,
    ApplicationCatalog, AppClassification, UsageRecord, Restriction,
    StudyResource, StudySchedule, StudySession, AgentDecision,
    AgentAction, RefreshToken, PairingCode, AuditLog
)
from app.schemas.auth import UserRegisterRequest
from app.schemas.study import StudyResourceCreate, StudyScheduleCreate
from app.main import app

EXPECTED_TABLES = [
    "users",
    "devices",
    "roles",
    "permissions",
    "user_roles",
    "role_permissions",
    "application_catalog",
    "app_classifications",
    "usage_records",
    "restrictions",
    "study_resources",
    "study_schedules",
    "study_sessions",
    "agent_decisions",
    "agent_actions",
    "refresh_tokens",
    "pairing_codes",
    "audit_logs"
]

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    init_db()
    yield

def test_18_tables_created():
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    for table in EXPECTED_TABLES:
        assert table in existing_tables, f"Expected table '{table}' not found in database."
    assert len(EXPECTED_TABLES) == 18

def test_rbac_roles_and_permissions_seeded():
    db = SessionLocal()
    try:
        roles = db.query(Role).all()
        role_names = [r.name for r in roles]
        assert "OWNER" in role_names
        assert "DEVICE" in role_names
        assert "AGENT" in role_names

        owner_role = db.query(Role).filter(Role.name == "OWNER").first()
        assert owner_role is not None
        assert len(owner_role.role_permissions) >= 5

        device_role = db.query(Role).filter(Role.name == "DEVICE").first()
        assert device_role is not None
        device_perms = [rp.permission.code for rp in device_role.role_permissions]
        assert "usage:submit" in device_perms
        assert "commands:receive" in device_perms
    finally:
        db.close()

def test_application_catalog_seeded():
    db = SessionLocal()
    try:
        apps = db.query(ApplicationCatalog).all()
        package_names = [a.package_name for a in apps]
        assert "com.instagram.android" in package_names
        assert "com.google.android.youtube" in package_names
    finally:
        db.close()

def test_sqlite_foreign_key_enforcement():
    db = SessionLocal()
    try:
        # Attempt to insert Device with non-existent user_id
        invalid_device = Device(
            user_id="non-existent-user-id-000",
            device_fingerprint="test_fingerprint_dummy_xyz",
            device_name="Test Phone"
        )
        db.add(invalid_device)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()

def test_unique_constraint_on_package_name():
    db = SessionLocal()
    try:
        duplicate_app = ApplicationCatalog(
            package_name="com.instagram.android", # already exists
            app_name="Instagram Duplicate",
            default_category="Social"
        )
        db.add(duplicate_app)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()

def test_pydantic_schemas_validation():
    # Valid user register
    user_data = UserRegisterRequest(
        username="john_doe",
        email="john@example.com",
        password="strongpassword123"
    )
    assert user_data.username == "john_doe"

    # Valid study resource
    resource = StudyResourceCreate(
        name="LeetCode 75",
        url="https://leetcode.com/studyplan/leetcode-75/",
        category="LeetCode",
        subject="Algorithms",
        priority=5
    )
    assert resource.priority == 5

    # Valid study schedule
    schedule = StudyScheduleCreate(
        subject="Evening Focus Block",
        start_time="19:00",
        end_time="21:00",
        break_interval_minutes=15,
        days_of_week=["Mon", "Tue", "Wed"]
    )
    assert schedule.start_time == "19:00"

def test_fastapi_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "UP"
        assert data["service"] == "FocusStudyAgent-FastAPI"
        assert data["database"]["status"] == "HEALTHY"
        assert data["database"]["engine"] == "SQLite"
