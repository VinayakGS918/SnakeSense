import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import GeoPoint


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(120), nullable=False, default="Karnataka")
    address: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[tuple[float, float]] = mapped_column(GeoPoint, nullable=False)
    services: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    is_24x7: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    phone_primary: Mapped[str] = mapped_column(String(32), nullable=False)
    phone_emergency: Mapped[str] = mapped_column(String(32), nullable=False)
    sms_alert_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Phase A: Live hospital readiness
    icu_beds_available: Mapped[int] = mapped_column(default=0, nullable=False)
    ventilators_available: Mapped[int] = mapped_column(default=0, nullable=False)
    blood_bank_ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    physician_on_duty: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    readiness_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Data quality & onboarding governance
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="approved")
    is_demo_record: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verification_prompts_sent: Mapped[int] = mapped_column(default=0, nullable=False)
    verification_confirmations: Mapped[int] = mapped_column(default=0, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    stock_batches = relationship(
        "AntivenomStock",
        back_populates="hospital",
        cascade="all, delete-orphan",
        order_by="AntivenomStock.expiry_date.asc()",
    )
    staff_users = relationship("User", back_populates="hospital", foreign_keys="User.hospital_id")
    incidents = relationship("Incident", back_populates="assigned_hospital")
