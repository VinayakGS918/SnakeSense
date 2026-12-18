import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, require_roles, verify_reporter_token
from app.core.database import get_db
from app.models.dispatch_dpdp import DPDPAuditLog
from app.models.incident import Incident
from app.models.user import User, UserRole
from app.services.incident_service import withdraw_incident_consent

router = APIRouter(prefix="/dpdp", tags=["DPDP Privacy & Consent"])


@router.post("/incidents/{incident_id}/withdraw-consent")
def withdraw_consent(
    incident_id: uuid.UUID,
    user: User | None = Depends(get_optional_user),
    has_reporter_token: bool = Depends(verify_reporter_token),
    db: Session = Depends(get_db),
) -> dict:
    """Anonymize personal identifiers on an incident upon DPDP Act consent withdrawal."""
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    allowed = (
        has_reporter_token
        or (user is not None and (user.role == UserRole.ADMIN or incident.reported_by_user_id == user.id))
    )
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    updated = withdraw_incident_consent(db, incident, actor_user_id=user.id if user else None)
    return {
        "status": "anonymized",
        "reference_code": updated.reference_code,
        "consent_given": updated.consent_given,
    }


@router.get("/audit-logs")
def list_dpdp_audit_logs(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = list(db.scalars(select(DPDPAuditLog).order_by(DPDPAuditLog.created_at.desc()).limit(100)).all())
    return [
        {
            "id": str(lg.id),
            "action": lg.action,
            "resource_type": lg.resource_type,
            "resource_id": lg.resource_id,
            "details": lg.details,
            "created_at": lg.created_at.isoformat(),
        }
        for lg in logs
    ]
