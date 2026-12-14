from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, generate_uuid, utc_now

class AgentDecision(Base):
    __tablename__ = "agent_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id", ondelete="SET NULL"), nullable=True, index=True)
    package_name: Mapped[str] = mapped_column(String(128), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False) # ALLOW, INTERRUPT, LAUNCH_STUDY, NOTIFY
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    rule_triggered: Mapped[str] = mapped_column(String(128), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)

    actions = relationship("AgentAction", back_populates="decision", cascade="all, delete-orphan")

class AgentAction(Base):
    __tablename__ = "agent_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    decision_id: Mapped[str] = mapped_column(String(36), ForeignKey("agent_decisions.id", ondelete="CASCADE"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False) # INTERRUPT, LAUNCH_URL, LOCK_APP
    payload: Mapped[str] = mapped_column(Text, default="{}", nullable=False) # JSON encoded action details
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False) # PENDING, SENT, EXECUTED, FAILED
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    decision = relationship("AgentDecision", back_populates="actions")
    device = relationship("Device", back_populates="actions")
