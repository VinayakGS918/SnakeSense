import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import GeoPoint


class IncidentStatus(str, enum.Enum):
    REPORTED = "reported"
    HOSPITAL_NOTIFIED = "hospital_notified"
    EN_ROUTE = "en_route"
    ARRIVED = "arrived"
    ADMITTED = "admitted"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reference_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    reported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_hospital_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), index=True
    )
    # Victim location is strictly private; never exposed on public endpoints.
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[tuple[float, float]] = mapped_column(GeoPoint, nullable=False)
    location_source: Mapped[str] = mapped_column(String(32), nullable=False, default="gps")
    location_label: Mapped[str | None] = mapped_column(String(255), nullable=True)

    victim_age_band: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown")
    reported_by_role: Mapped[str] = mapped_column(String(32), nullable=False, default="citizen")
    symptoms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    symptom_timeline: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    severity_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    bite_time_minutes_ago: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    callback_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    consent_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    retention_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    status: Mapped[IncidentStatus] = mapped_column(
        Enum(
            IncidentStatus, name="incident_status", values_callable=lambda x: [e.value for e in x]
        ),
        nullable=False,
        default=IncidentStatus.REPORTED,
        index=True,
    )
    pre_alert_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sms_fallback_payload: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    assigned_hospital = relationship("Hospital", back_populates="incidents")
    events = relationship(
        "IncidentEvent",
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="IncidentEvent.created_at.asc()",
    )


class IncidentEvent(Base):
    __tablename__ = "incident_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

    incident = relationship("Incident", back_populates="events")
