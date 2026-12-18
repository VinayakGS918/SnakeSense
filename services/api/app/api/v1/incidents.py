import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import (
    get_optional_user,
    require_roles,
    verify_reporter_token,
)
from app.core.database import get_db
from app.core.dispatch import dispatch_108_for_incident
from app.models.hospital import Hospital
from app.models.incident import Incident
from app.models.user import User, UserRole
from app.schemas.incident import (
    AmbulanceDispatchRead,
    HandoverCardResponse,
    IncidentCreate,
    IncidentCreatedResponse,
    IncidentPreAlertRequest,
    IncidentRead,
    IncidentStatusUpdate,
)
from app.services.incident_service import (
    build_handover_card,
    create_incident,
    send_hospital_pre_alert,
    to_incident_read,
    update_incident_status,
)

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def _can_access_incident(
    incident: Incident,
    user: User | None,
    has_reporter_token: bool,
) -> bool:
    if has_reporter_token:
        return True
    if user is None:
        return False
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.HOSPITAL_STAFF:
        return user.hospital_id is not None and incident.assigned_hospital_id == user.hospital_id
    return incident.reported_by_user_id == user.id


@router.post("", response_model=IncidentCreatedResponse, status_code=status.HTTP_201_CREATED)
def report_incident(
    payload: IncidentCreate,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> IncidentCreatedResponse:
    """Create a snakebite incident report. Works with or without authentication."""
    return create_incident(db, payload, actor_user_id=user.id if user else None)


@router.get("/incoming", response_model=list[IncidentRead])
def list_incoming_incidents(
    hospital_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[IncidentRead]:
    """
    Incoming incidents queue for hospital staff and admins.
    Safety rule: Individual victim locations are never exposed publicly.
    """
    stmt = (
        select(Incident)
        .options(selectinload(Incident.assigned_hospital), selectinload(Incident.events))
        .order_by(Incident.reported_at.desc())
        .limit(100)
    )
    if user.role == UserRole.HOSPITAL_STAFF:
        if user.hospital_id is None:
            return []
        stmt = stmt.where(Incident.assigned_hospital_id == user.hospital_id)
    elif hospital_id is not None:
        stmt = stmt.where(Incident.assigned_hospital_id == hospital_id)

    incidents = list(db.scalars(stmt).all())
    return [to_incident_read(inc) for inc in incidents]


@router.get("/{incident_id}", response_model=IncidentRead)
def get_incident(
    incident_id: uuid.UUID,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> IncidentRead:
    incident = db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(selectinload(Incident.assigned_hospital), selectinload(Incident.events))
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if not _can_access_incident(incident, user, has_reporter_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this incident",
        )
    return to_incident_read(incident)


@router.patch("/{incident_id}/status", response_model=IncidentRead)
def patch_incident_status(
    incident_id: uuid.UUID,
    payload: IncidentStatusUpdate,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> IncidentRead:
    incident = db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(selectinload(Incident.assigned_hospital), selectinload(Incident.events))
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    if not _can_access_incident(incident, user, has_reporter_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    # Citizens / anonymous reporters can only mark en_route or cancelled
    if user is None or user.role == UserRole.CITIZEN:
        if payload.status.value not in ("en_route", "cancelled"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only hospital staff or admins can record arrival, admission, or resolution",
            )

    updated = update_incident_status(db, incident, payload, actor_user_id=user.id if user else None)
    return to_incident_read(updated)


@router.post("/{incident_id}/pre-alert")
def trigger_pre_alert(
    incident_id: uuid.UUID,
    payload: IncidentPreAlertRequest,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> dict:
    incident = db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(selectinload(Incident.assigned_hospital), selectinload(Incident.events))
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if not _can_access_incident(incident, user, has_reporter_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    target_hosp_id = payload.hospital_id or incident.assigned_hospital_id
    if target_hosp_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No target hospital specified or assigned",
        )
    hospital = db.get(Hospital, target_hosp_id)
    if hospital is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")

    delivered, provider, updated = send_hospital_pre_alert(
        db,
        incident,
        hospital,
        actor_user_id=user.id if user else None,
        message_override=payload.message_override,
    )
    return {
        "delivered": delivered,
        "provider": provider,
        "incident": to_incident_read(updated, hospital_name=hospital.name),
    }


@router.post("/{incident_id}/dispatch-108", response_model=AmbulanceDispatchRead)
def request_108_ambulance(
    incident_id: uuid.UUID,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> AmbulanceDispatchRead:
    """Dispatch victim coordinates, severity flags, and assigned hospital to the 108 adapter and log attempt."""
    incident = db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(selectinload(Incident.assigned_hospital))
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if not _can_access_incident(incident, user, has_reporter_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    row = dispatch_108_for_incident(
        db,
        incident,
        incident.assigned_hospital,
        actor_user_id=user.id if user else None,
    )
    return AmbulanceDispatchRead.model_validate(row)


@router.get("/{incident_id}/handover", response_model=HandoverCardResponse)
def get_incident_handover(
    incident_id: uuid.UUID,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> HandoverCardResponse:
    """Return chronological Pre-Arrival Clinical Handover summary for receiving emergency physicians."""
    incident = db.scalar(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(selectinload(Incident.assigned_hospital))
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if not _can_access_incident(incident, user, has_reporter_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    return build_handover_card(incident)
