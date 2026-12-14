from sqlalchemy.orm import Session
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.models import Role, Permission, RolePermission, ApplicationCatalog

DEFAULT_PERMISSIONS = [
    ("settings:manage", "Full control over owner settings and security"),
    ("restrictions:manage", "Create, edit, and delete application restrictions"),
    ("resources:manage", "Manage educational study resources"),
    ("schedules:manage", "Manage focus schedules and study hours"),
    ("devices:manage", "Pair and revoke companion mobile devices"),
    ("reports:view", "View historical analytics and reports"),
    ("usage:submit", "Submit application usage events from mobile device"),
    ("commands:receive", "Receive and acknowledge intervention commands"),
    ("agent:evaluate", "Evaluate productivity policies and generate action commands")
]

DEFAULT_ROLES = {
    "OWNER": [
        "settings:manage", "restrictions:manage", "resources:manage",
        "schedules:manage", "devices:manage", "reports:view", "agent:evaluate",
        "usage:submit"
    ],
    "DEVICE": [
        "usage:submit", "commands:receive", "agent:evaluate"
    ],
    "AGENT": [
        "agent:evaluate"
    ]
}

DEFAULT_APPS = [
    ("com.instagram.android", "Instagram", "Social Media"),
    ("com.zhiliaoapp.musically", "TikTok", "Short Video"),
    ("com.reddit.frontpage", "Reddit", "Social & Forums"),
    ("com.google.android.youtube", "YouTube", "Video"),
    ("com.android.chrome", "Google Chrome", "Web Browser"),
    ("com.whatsapp", "WhatsApp", "Messaging"),
    ("com.facebook.katana", "Facebook", "Social Media"),
    ("com.twitter.android", "X (Twitter)", "Social Media")
]

def init_db():
    # 1. Create all 18 tables in SQLite
    Base.metadata.create_all(bind=engine)

    # 2. Seed initial RBAC roles & permissions
    db: Session = SessionLocal()
    try:
        # Seed permissions
        perm_map = {}
        for code, desc in DEFAULT_PERMISSIONS:
            perm = db.query(Permission).filter(Permission.code == code).first()
            if not perm:
                perm = Permission(code=code, description=desc)
                db.add(perm)
                db.flush()
            perm_map[code] = perm

        # Seed roles
        for role_name, perm_codes in DEFAULT_ROLES.items():
            role = db.query(Role).filter(Role.name == role_name).first()
            if not role:
                role = Role(name=role_name, description=f"System {role_name} role")
                db.add(role)
                db.flush()
            
            # Map role permissions
            for pcode in perm_codes:
                perm_obj = perm_map.get(pcode)
                if perm_obj:
                    exists = db.query(RolePermission).filter(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm_obj.id
                    ).first()
                    if not exists:
                        db.add(RolePermission(role_id=role.id, permission_id=perm_obj.id))

        # Seed application catalog
        for pkg, name, cat in DEFAULT_APPS:
            app_entry = db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == pkg).first()
            if not app_entry:
                db.add(ApplicationCatalog(package_name=pkg, app_name=name, default_category=cat))

        db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
    print("Database tables and seed data initialized successfully.")
