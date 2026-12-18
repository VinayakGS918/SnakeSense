import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_hospital_access, require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.core.redis_client import cache_client
from app.models.hospital import Hospital
from app.models.user import User, UserRole
from app.schemas.hospital import (
    HospitalCreate,
    HospitalRead,
    HospitalReadinessUpdate,
    HospitalUpdate,
    NearbyHospitalsResponse,
)
from app.services.hospital_ranking import rank_nearby_hospitals

router = APIRouter(prefix="/hospitals", tags=["Hospitals"])


@router.get("/nearby", response_model=NearbyHospitalsResponse)
def get_nearby_hospitals(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_km: float | None = Query(default=None, gt=0.0, le=500.0),
    symptoms: list[str] | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> NearbyHospitalsResponse:
    settings = get_settings()
    effective_radius = radius_km if radius_km is not None else settings.DEFAULT_SEARCH_RADIUS_KM
    ranked = rank_nearby_hospitals(
        db=db,
        latitude=lat,
        longitude=lon,
        radius_km=effective_radius,
        symptoms=symptoms,
        limit=limit,
    )
    return NearbyHospitalsResponse(
        query_latitude=lat,
        query_longitude=lon,
        radius_km=effective_radius,
        freshness_threshold_hours=settings.STOCK_FRESHNESS_HOURS,
        total_found=len(ranked),
        hospitals=ranked,
    )


@router.get("", response_model=list[HospitalRead])
def list_hospitals(
    district: str | None = Query(default=None),
    include_inactive: bool = Query(default=False),
    include_unapproved: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[HospitalRead]:
    stmt = select(Hospital).order_by(Hospital.name.asc())
    if not include_inactive:
        stmt = stmt.where(Hospital.is_active.is_(True))
    if not include_unapproved:
        stmt = stmt.where(Hospital.approval_status == "approved", Hospital.is_demo_record.is_(False))
    if district:
        stmt = stmt.where(Hospital.district.ilike(f"%{district.strip()}%"))
    hospitals = list(db.scalars(stmt).all())
    return [HospitalRead.model_validate(h) for h in hospitals]


@router.post("", response_model=HospitalRead, status_code=status.HTTP_201_CREATED)
def create_hospital(
    payload: HospitalCreate,
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> HospitalRead:
    hospital = Hospital(
        name=payload.name,
        district=payload.district,
        state=payload.state,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location=(payload.latitude, payload.longitude),
        services=payload.services,
        is_24x7=payload.is_24x7,
        phone_primary=payload.phone_primary,
        phone_emergency=payload.phone_emergency,
        sms_alert_number=payload.sms_alert_number,
        last_confirmed_at=datetime.now(UTC),
    )
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    cache_client.delete_prefix("nearby:")
    return HospitalRead.model_validate(hospital)


@router.get("/{hospital_id}", response_model=HospitalRead)
def get_hospital(hospital_id: uuid.UUID, db: Session = Depends(get_db)) -> HospitalRead:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")
    return HospitalRead.model_validate(hospital)


@router.patch("/{hospital_id}", response_model=HospitalRead)
def update_hospital(
    hospital_id: uuid.UUID,
    payload: HospitalUpdate,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> HospitalRead:
    _user, hospital = access
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(hospital, field, value)
    hospital.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(hospital)
    cache_client.delete_prefix("nearby:")
    return HospitalRead.model_validate(hospital)


@router.patch("/{hospital_id}/readiness", response_model=HospitalRead)
def update_hospital_readiness(
    hospital_id: uuid.UUID,
    payload: HospitalReadinessUpdate,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> HospitalRead:
    _user, hospital = access
    now = datetime.now(UTC)
    hospital.icu_beds_available = payload.icu_beds_available
    hospital.ventilators_available = payload.ventilators_available
    hospital.blood_bank_ready = payload.blood_bank_ready
    hospital.physician_on_duty = payload.physician_on_duty
    hospital.readiness_updated_at = now
    hospital.updated_at = now
    db.commit()
    db.refresh(hospital)
    cache_client.delete_prefix("nearby:")
    return HospitalRead.model_validate(hospital)
