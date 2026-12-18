import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CaseOutcome(Base):
    """Anonymized post-incident clinical outcome & retrospective vial usage recorded by hospital staff."""

    __tablename__ = "case_outcomes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    hospital_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    district: Mapped[str] = mapped_column(String(100), nullable=False, default="Bengaluru Urban", index=True)
    arrival_delay_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False, default="recovered")
    complications: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    asv_reaction: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    vials_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
