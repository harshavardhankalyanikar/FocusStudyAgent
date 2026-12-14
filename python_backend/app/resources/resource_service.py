import random
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models import StudyResource

class ResourceService:
    @staticmethod
    def get_enabled_resources(db: Session, user_id: str, subject: Optional[str] = None) -> List[StudyResource]:
        """Fetch all enabled study resources for a user, optionally filtered by subject."""
        query = db.query(StudyResource).filter(
            StudyResource.user_id == user_id,
            StudyResource.is_enabled == True
        )
        if subject:
            subject_resources = query.filter(StudyResource.subject.ilike(f"%{subject}%")).all()
            if subject_resources:
                return subject_resources
        return query.order_by(desc(StudyResource.priority), desc(StudyResource.created_at)).all()

    @staticmethod
    def select_best_resource(db: Session, user_id: str, preferred_subject: Optional[str] = None) -> Optional[StudyResource]:
        """
        Selects the most suitable study resource for redirection.
        Prioritizes resources matching the preferred subject, weighted by priority (1 to 5).
        Falls back to a default learning resource if none are configured.
        """
        resources = ResourceService.get_enabled_resources(db, user_id, preferred_subject)
        if not resources:
            # Fallback if user has no configured resources
            return None

        # Weighted selection based on priority
        weights = [max(1, r.priority) for r in resources]
        selected = random.choices(resources, weights=weights, k=1)[0]
        return selected

    @staticmethod
    def create_resource(db: Session, user_id: str, name: str, url: str, category: str, subject: str, priority: int = 3) -> StudyResource:
        resource = StudyResource(
            user_id=user_id,
            name=name,
            url=url,
            category=category,
            subject=subject,
            priority=priority,
            is_enabled=True
        )
        db.add(resource)
        db.commit()
        db.refresh(resource)
        return resource
