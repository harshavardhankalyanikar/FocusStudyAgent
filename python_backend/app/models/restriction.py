from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, generate_uuid, utc_now

class Restriction(Base):
    __tablename__ = "restrictions"
    __table_args__ = (
        UniqueConstraint("user_id", "package_name", name="uq_user_package_restriction"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    package_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    threshold_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    restriction_type: Mapped[str] = mapped_column(String(32), default="INTERRUPT_AND_REDIRECT", nullable=False) # BLOCK, INTERRUPT_AND_REDIRECT
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="restrictions")
