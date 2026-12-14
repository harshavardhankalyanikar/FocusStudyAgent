from typing import List, Dict, Any
from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.session import get_db
from app.models import ApplicationCatalog, AppClassification, UsageRecord, Device
from app.schemas.application import AppClassificationUpdate, ApplicationItemOut
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/applications", tags=["Application Management"])

@router.get("", response_model=List[ApplicationItemOut])
def list_applications(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """
    Returns the catalog of monitored mobile applications, along with the user's
    custom classification, daily limits, and today's accumulated usage minutes.
    """
    catalog = db.query(ApplicationCatalog).all()
    today = date.today()
    now_utc = datetime.now(timezone.utc)

    # Get user device IDs
    devices = db.query(Device).filter(Device.user_id == actor.user_id).all()
    device_ids = [d.id for d in devices]

    items = []
    for app in catalog:
        # Ignore malformed UUID entries accidentally inserted as package names
        if "." not in app.package_name and len(app.package_name) == 36:
            continue

        # User classification
        user_class = db.query(AppClassification).filter(
            AppClassification.user_id == actor.user_id,
            AppClassification.package_name == app.package_name
        ).first()

        classification = user_class.classification if user_class else ("EDUCATIONAL" if app.default_category in ["Education", "Learning"] else "DISTRACTING")
        limit = user_class.daily_limit_minutes if user_class else 60
        monitored = user_class.is_monitored if user_class else True
        updated_at = user_class.updated_at if user_class else now_utc

        # Today's usage
        usage_secs = 0
        if device_ids:
            secs = db.query(func.coalesce(func.sum(UsageRecord.duration_seconds), 0)).filter(
                UsageRecord.device_id.in_(device_ids),
                UsageRecord.package_name == app.package_name,
                UsageRecord.usage_date == today
            ).scalar()
            usage_secs = secs or 0

        items.append(ApplicationItemOut(
            id=user_class.id if user_class else app.id,
            package_name=app.package_name,
            name=app.app_name,
            classification=classification,
            daily_limit_minutes=limit,
            usage_today_minutes=int(usage_secs // 60),
            is_monitored=monitored,
            updated_at=updated_at
        ))

    return items

@router.put("/{package_name}")
def update_application_classification(
    package_name: str,
    payload: AppClassificationUpdate,
    actor: CurrentActor = Depends(require_permission("restrictions:manage")),
    db: Session = Depends(get_db)
):
    """
    Updates the classification (DISTRACTING, EDUCATIONAL, UNRESTRICTED),
    daily usage limit, or monitoring status for a package.
    """
    # Resolve if caller passed AppClassification.id instead of package_name
    existing_by_id = db.query(AppClassification).filter(
        AppClassification.id == package_name,
        AppClassification.user_id == actor.user_id
    ).first()
    lookup_key = existing_by_id.package_name if existing_by_id else package_name

    # Verify or create catalog entry
    catalog = db.query(ApplicationCatalog).filter(
        (ApplicationCatalog.package_name == lookup_key) | (ApplicationCatalog.id == lookup_key)
    ).first()
    
    if not catalog:
        catalog = ApplicationCatalog(
            package_name=lookup_key,
            app_name=lookup_key.split(".")[-1].capitalize(),
            default_category="General"
        )
        db.add(catalog)
        db.flush()

    target_pkg = catalog.package_name

    user_class = db.query(AppClassification).filter(
        AppClassification.user_id == actor.user_id,
        AppClassification.package_name == target_pkg
    ).first()

    if not user_class:
        user_class = AppClassification(
            user_id=actor.user_id,
            package_name=target_pkg,
            classification=payload.classification or "DISTRACTING",
            daily_limit_minutes=payload.daily_limit_minutes if payload.daily_limit_minutes is not None else 60,
            is_monitored=payload.is_monitored if payload.is_monitored is not None else True
        )
        db.add(user_class)
    else:
        if payload.classification is not None:
            user_class.classification = payload.classification
        if payload.daily_limit_minutes is not None:
            user_class.daily_limit_minutes = payload.daily_limit_minutes
        if payload.is_monitored is not None:
            user_class.is_monitored = payload.is_monitored

    db.commit()
    db.refresh(user_class)
    return {
        "success": True,
        "package_name": user_class.package_name,
        "classification": user_class.classification,
        "daily_limit_minutes": user_class.daily_limit_minutes,
        "is_monitored": user_class.is_monitored
    }
