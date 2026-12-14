from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database.session import get_db
from app.models import StudyResource, StudySchedule, StudySession
from app.schemas.study import (
    StudyResourceCreate,
    StudyResourceUpdate,
    StudyResourceOut,
    StudyScheduleCreate,
    StudyScheduleUpdate,
    StudyScheduleOut,
    StudySessionStart,
    StudySessionEnd,
    StudySessionOut
)
from app.authorization.rbac import get_current_actor, require_permission, CurrentActor

router = APIRouter(prefix="/study", tags=["Study Management"])

# --- Study Resources ---

@router.get("/resources", response_model=List[StudyResourceOut])
def list_resources(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Retrieve all study resources added by the user."""
    resources = db.query(StudyResource).filter(
        StudyResource.user_id == actor.user_id
    ).order_by(desc(StudyResource.priority), desc(StudyResource.created_at)).all()
    return resources

@router.post("/resources", response_model=StudyResourceOut, status_code=status.HTTP_201_CREATED)
def create_resource(
    payload: StudyResourceCreate,
    actor: CurrentActor = Depends(require_permission("resources:manage")),
    db: Session = Depends(get_db)
):
    """Add a new educational learning resource (YouTube video/channel, LeetCode, Coursera, etc.)."""
    res = StudyResource(
        user_id=actor.user_id,
        name=payload.name,
        url=str(payload.url),
        category=payload.category,
        subject=payload.subject,
        priority=payload.priority,
        is_enabled=payload.is_enabled
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res

@router.put("/resources/{resource_id}", response_model=StudyResourceOut)
def update_resource(
    resource_id: str,
    payload: StudyResourceUpdate,
    actor: CurrentActor = Depends(require_permission("resources:manage")),
    db: Session = Depends(get_db)
):
    res = db.query(StudyResource).filter(
        StudyResource.id == resource_id,
        StudyResource.user_id == actor.user_id
    ).first()
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study resource not found.")

    if payload.name is not None: res.name = payload.name
    if payload.url is not None: res.url = str(payload.url)
    if payload.category is not None: res.category = payload.category
    if payload.subject is not None: res.subject = payload.subject
    if payload.priority is not None: res.priority = payload.priority
    if payload.is_enabled is not None: res.is_enabled = payload.is_enabled

    db.commit()
    db.refresh(res)
    return res

@router.delete("/resources/{resource_id}")
def delete_resource(
    resource_id: str,
    actor: CurrentActor = Depends(require_permission("resources:manage")),
    db: Session = Depends(get_db)
):
    res = db.query(StudyResource).filter(
        StudyResource.id == resource_id,
        StudyResource.user_id == actor.user_id
    ).first()
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study resource not found.")

    db.delete(res)
    db.commit()
    return {"success": True, "message": "Study resource deleted."}

# --- Study Schedules ---

@router.get("/schedules", response_model=List[StudyScheduleOut])
def list_schedules(
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """List focus schedules."""
    schedules = db.query(StudySchedule).filter(
        StudySchedule.user_id == actor.user_id
    ).all()
    results = []
    for s in schedules:
        results.append(StudyScheduleOut(
            id=s.id,
            subject=s.subject,
            start_time=s.start_time,
            end_time=s.end_time,
            break_interval_minutes=s.break_interval_minutes,
            days_of_week=[d.strip() for d in s.days_of_week.split(",")],
            is_active=s.is_active,
            created_at=s.created_at
        ))
    return results

@router.post("/schedules", response_model=StudyScheduleOut, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: StudyScheduleCreate,
    actor: CurrentActor = Depends(require_permission("schedules:manage")),
    db: Session = Depends(get_db)
):
    sch = StudySchedule(
        user_id=actor.user_id,
        subject=payload.subject,
        start_time=payload.start_time,
        end_time=payload.end_time,
        break_interval_minutes=payload.break_interval_minutes,
        days_of_week=",".join(payload.days_of_week),
        is_active=payload.is_active
    )
    db.add(sch)
    db.commit()
    db.refresh(sch)
    return StudyScheduleOut(
        id=sch.id,
        subject=sch.subject,
        start_time=sch.start_time,
        end_time=sch.end_time,
        break_interval_minutes=sch.break_interval_minutes,
        days_of_week=payload.days_of_week,
        is_active=sch.is_active,
        created_at=sch.created_at
    )

@router.put("/schedules/{schedule_id}", response_model=StudyScheduleOut)
def update_schedule(
    schedule_id: str,
    payload: StudyScheduleUpdate,
    actor: CurrentActor = Depends(require_permission("schedules:manage")),
    db: Session = Depends(get_db)
):
    sch = db.query(StudySchedule).filter(
        StudySchedule.id == schedule_id,
        StudySchedule.user_id == actor.user_id
    ).first()
    if not sch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    if payload.subject is not None: sch.subject = payload.subject
    if payload.start_time is not None: sch.start_time = payload.start_time
    if payload.end_time is not None: sch.end_time = payload.end_time
    if payload.break_interval_minutes is not None: sch.break_interval_minutes = payload.break_interval_minutes
    if payload.days_of_week is not None: sch.days_of_week = ",".join(payload.days_of_week)
    if payload.is_active is not None: sch.is_active = payload.is_active

    db.commit()
    db.refresh(sch)
    return StudyScheduleOut(
        id=sch.id,
        subject=sch.subject,
        start_time=sch.start_time,
        end_time=sch.end_time,
        break_interval_minutes=sch.break_interval_minutes,
        days_of_week=[d.strip() for d in sch.days_of_week.split(",")],
        is_active=sch.is_active,
        created_at=sch.created_at
    )

@router.delete("/schedules/{schedule_id}")
def delete_schedule(
    schedule_id: str,
    actor: CurrentActor = Depends(require_permission("schedules:manage")),
    db: Session = Depends(get_db)
):
    sch = db.query(StudySchedule).filter(
        StudySchedule.id == schedule_id,
        StudySchedule.user_id == actor.user_id
    ).first()
    if not sch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found.")

    db.delete(sch)
    db.commit()
    return {"success": True, "message": "Schedule deleted."}

# --- Study Sessions ---

@router.post("/sessions/start")
def start_study_session(
    payload: StudySessionStart,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Initiates an active study session, automatically enforcing strict focus."""
    # End any dangling active session
    dangling = db.query(StudySession).filter(
        StudySession.user_id == actor.user_id,
        StudySession.is_completed == False
    ).all()
    now = datetime.now(timezone.utc)
    for d in dangling:
        d.is_completed = True
        d.end_time = now
        diff = max(0, (now - d.start_time).total_seconds())
        d.duration_minutes = int(diff // 60)

    session = StudySession(
        user_id=actor.user_id,
        subject=payload.subject,
        resource_id=payload.resource_id,
        start_time=now,
        is_completed=False
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {
        "success": True,
        "session_id": session.id,
        "subject": session.subject,
        "start_time": session.start_time.isoformat()
    }

@router.post("/sessions/end")
def end_study_session(
    payload: StudySessionEnd,
    actor: CurrentActor = Depends(get_current_actor),
    db: Session = Depends(get_db)
):
    """Concludes an active study session and records the total duration."""
    session = db.query(StudySession).filter(
        StudySession.id == payload.session_id,
        StudySession.user_id == actor.user_id
    ).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study session not found.")

    now = datetime.now(timezone.utc)
    session.end_time = now
    session.is_completed = True
    session.notes = payload.notes
    
    # Calculate duration
    start = session.start_time
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    diff_secs = max(0, (now - start).total_seconds())
    session.duration_minutes = max(1, int(diff_secs // 60))

    db.commit()
    db.refresh(session)
    return {
        "success": True,
        "session_id": session.id,
        "duration_minutes": session.duration_minutes,
        "is_completed": True
    }
