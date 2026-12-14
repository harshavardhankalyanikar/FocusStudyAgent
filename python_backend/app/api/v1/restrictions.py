from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Restriction, ApplicationCatalog
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/restrictions", tags=["Restrictions & Thresholds"])

class RestrictionCreate(BaseModel):
    package_name: str
    threshold_minutes: int = Field(60, ge=1, le=1440)
    restriction_type: str = "INTERRUPT_AND_REDIRECT" # BLOCK, INTERRUPT_AND_REDIRECT
    is_enabled: bool = True

class RestrictionUpdate(BaseModel):
    threshold_minutes: Optional[int] = Field(None, ge=1, le=1440)
    restriction_type: Optional[str] = None
    is_enabled: Optional[bool] = None

class RestrictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    package_name: str
    app_name: str
    threshold_minutes: int
    restriction_type: str
    is_enabled: bool

@router.get("", response_model=List[RestrictionOut])
def list_restrictions(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """List all application restrictions configured by the owner."""
    restrictions = db.query(Restriction).filter(Restriction.user_id == actor.user_id).all()
    results = []
    for r in restrictions:
        cat = db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == r.package_name).first()
        results.append(RestrictionOut(
            id=r.id,
            package_name=r.package_name,
            app_name=cat.app_name if cat else r.package_name.split(".")[-1].capitalize(),
            threshold_minutes=r.threshold_minutes,
            restriction_type=r.restriction_type,
            is_enabled=r.is_enabled
        ))
    return results

@router.post("", response_model=RestrictionOut)
def create_or_update_restriction(
    payload: RestrictionCreate,
    actor: CurrentActor = Depends(require_permission("restrictions:manage")),
    db: Session = Depends(get_db)
):
    """Create or update a threshold restriction for a specific package."""
    existing = db.query(Restriction).filter(
        Restriction.user_id == actor.user_id,
        Restriction.package_name == payload.package_name
    ).first()

    if existing:
        existing.threshold_minutes = payload.threshold_minutes
        existing.restriction_type = payload.restriction_type
        existing.is_enabled = payload.is_enabled
        db.commit()
        db.refresh(existing)
        target = existing
    else:
        new_restr = Restriction(
            user_id=actor.user_id,
            package_name=payload.package_name,
            threshold_minutes=payload.threshold_minutes,
            restriction_type=payload.restriction_type,
            is_enabled=payload.is_enabled
        )
        db.add(new_restr)
        db.commit()
        db.refresh(new_restr)
        target = new_restr

    cat = db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == target.package_name).first()
    return RestrictionOut(
        id=target.id,
        package_name=target.package_name,
        app_name=cat.app_name if cat else target.package_name.split(".")[-1].capitalize(),
        threshold_minutes=target.threshold_minutes,
        restriction_type=target.restriction_type,
        is_enabled=target.is_enabled
    )

@router.put("/{restriction_id}", response_model=RestrictionOut)
def update_restriction(
    restriction_id: str,
    payload: RestrictionUpdate,
    actor: CurrentActor = Depends(require_permission("restrictions:manage")),
    db: Session = Depends(get_db)
):
    restr = db.query(Restriction).filter(
        Restriction.id == restriction_id,
        Restriction.user_id == actor.user_id
    ).first()
    if not restr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restriction not found.")

    if payload.threshold_minutes is not None:
        restr.threshold_minutes = payload.threshold_minutes
    if payload.restriction_type is not None:
        restr.restriction_type = payload.restriction_type
    if payload.is_enabled is not None:
        restr.is_enabled = payload.is_enabled

    db.commit()
    db.refresh(restr)
    cat = db.query(ApplicationCatalog).filter(ApplicationCatalog.package_name == restr.package_name).first()
    return RestrictionOut(
        id=restr.id,
        package_name=restr.package_name,
        app_name=cat.app_name if cat else restr.package_name.split(".")[-1].capitalize(),
        threshold_minutes=restr.threshold_minutes,
        restriction_type=restr.restriction_type,
        is_enabled=restr.is_enabled
    )

@router.delete("/{restriction_id}")
def delete_restriction(
    restriction_id: str,
    actor: CurrentActor = Depends(require_permission("restrictions:manage")),
    db: Session = Depends(get_db)
):
    restr = db.query(Restriction).filter(
        Restriction.id == restriction_id,
        Restriction.user_id == actor.user_id
    ).first()
    if not restr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restriction not found.")

    db.delete(restr)
    db.commit()
    return {"success": True, "message": "Restriction deleted successfully."}
