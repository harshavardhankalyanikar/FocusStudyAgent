from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base, generate_uuid, utc_now

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_type: Mapped[str] = mapped_column(String(32), default="USER", nullable=False) # USER, DEVICE, AGENT, SYSTEM
    action: Mapped[str] = mapped_column(String(64), nullable=False) # e.g. AUTH_LOGIN, DEVICE_PAIR, RESTRICTION_TRIGGER
    resource: Mapped[str] = mapped_column(String(128), nullable=True)
    details: Mapped[str] = mapped_column(Text, default="{}", nullable=False) # Sanitized JSON
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
