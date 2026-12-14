from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base, generate_uuid, utc_now

class ApplicationCatalog(Base):
    __tablename__ = "application_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    package_name: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    app_name: Mapped[str] = mapped_column(String(128), nullable=False)
    icon_url: Mapped[str] = mapped_column(String(256), nullable=True)
    default_category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)

    classifications = relationship("AppClassification", back_populates="catalog_entry")

class AppClassification(Base):
    __tablename__ = "app_classifications"
    __table_args__ = (
        UniqueConstraint("user_id", "package_name", name="uq_user_package_classification"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    package_name: Mapped[str] = mapped_column(String(128), ForeignKey("application_catalog.package_name", ondelete="CASCADE"), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(32), default="DISTRACTING", nullable=False) # DISTRACTING, EDUCATIONAL, UNRESTRICTED
    daily_limit_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    is_monitored: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="classifications")
    catalog_entry = relationship("ApplicationCatalog", back_populates="classifications")
