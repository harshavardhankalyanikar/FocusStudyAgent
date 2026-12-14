from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, generate_uuid, utc_now

class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(128), default="Android Device", nullable=False)
    device_fingerprint: Mapped[str] = mapped_column(String(256), unique=True, index=True, nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=True)
    android_version: Mapped[str] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="devices")
    usage_records = relationship("UsageRecord", back_populates="device", cascade="all, delete-orphan")
    actions = relationship("AgentAction", back_populates="device", cascade="all, delete-orphan")
