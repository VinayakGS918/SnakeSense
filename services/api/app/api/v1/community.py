"""Phase B Community Reach & Prevention API: verified rescuers and DPDP opt-in seasonal alerts."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, require_roles
from app.core.database import get_db
from app.core.dispatch import record_dpdp_audit
from app.core.sms import get_sms_provider
from app.models.community import SeasonalAlertSubscription, VerifiedRescuer
from app.models.user import User, UserRole
from app.schemas.community import (
    RescuerDirectoryResponse,
    RescuerVerifyRequest,
    SeasonalAlertSendRequest,
    SeasonalAlertSubscribeRequest,
    SeasonalAlertUnsubscribeRequest,
    VerifiedRescuerCreate,
    VerifiedRescuerRead,
)

router = APIRouter(prefix="/community", tags=["Community Reach & Prevention"])

VICTIM_FIRST_NOTICE = (
    "MEDICAL EMERGENCY FIRST: If someone has been bitten, go to the nearest hospital and call 108 immediately. "
    "Never delay hospital transport to catch, kill, or photograph a snake. Use this directory only when an unbitten "
    "snake is inside a home, school, or farm."
)


@router.get("/rescuers", response_model=RescuerDirectoryResponse)
def list_verified_rescuers(
    district: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
) -> RescuerDirectoryResponse:
    """Public directory listing ONLY admin-verified active snake rescuers."""
    stmt = (
        select(VerifiedRescuer)
        .where(VerifiedRescuer.is_verified.is_(True), VerifiedRescuer.is_active.is_(True))
        .order_by(VerifiedRescuer.district.asc(), VerifiedRescuer.full_name.asc())
    )
    if district:
        stmt = stmt.where(VerifiedRescuer.district.ilike(f"%{district.strip()}%"))
    rescuers = list(db.scalars(stmt).all())
    return RescuerDirectoryResponse(
        hospital_first_notice=VICTIM_FIRST_NOTICE,
        total_verified=len(rescuers),
        rescuers=[VerifiedRescuerRead.model_validate(r) for r in rescuers],
    )


@router.get("/rescuers/pending", response_model=list[VerifiedRescuerRead])
def list_pending_rescuers(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[VerifiedRescuerRead]:
    """Admin-only view of rescuer entries awaiting verification."""
    stmt = select(VerifiedRescuer).where(VerifiedRescuer.is_verified.is_(False)).order_by(VerifiedRescuer.created_at.desc())
    return [VerifiedRescuerRead.model_validate(r) for r in db.scalars(stmt).all()]


@router.post("/rescuers", response_model=VerifiedRescuerRead, status_code=status.HTTP_201_CREATED)
def submit_rescuer(
    payload: VerifiedRescuerCreate,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> VerifiedRescuerRead:
    """Submit a wildlife rescuer. Only admins can publish as immediately verified; others remain pending."""
    is_admin = user is not None and user.role == UserRole.ADMIN
    verified_flag = bool(is_admin and payload.verify_immediately)
    rescuer = VerifiedRescuer(
        full_name=payload.full_name,
        district=payload.district,
        state=payload.state,
        phone=payload.phone,
        organization=payload.organization,
        authorization_id=payload.authorization_id,
        notes=payload.notes,
        is_verified=verified_flag,
        verified_by=user.id if verified_flag and user else None,
    )
    db.add(rescuer)
    db.flush()
    record_dpdp_audit(
        db,
        action="rescuer_submitted",
        resource_type="verified_rescuer",
        resource_id=str(rescuer.id),
        actor_user_id=user.id if user else None,
        details={"district": payload.district, "verified": verified_flag},
    )
    db.commit()
    db.refresh(rescuer)
    return VerifiedRescuerRead.model_validate(rescuer)


@router.patch("/rescuers/{rescuer_id}/verify", response_model=VerifiedRescuerRead)
def verify_rescuer(
    rescuer_id: uuid.UUID,
    payload: RescuerVerifyRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> VerifiedRescuerRead:
    """Admin-only approval/rejection of a wildlife rescuer."""
    rescuer = db.get(VerifiedRescuer, rescuer_id)
    if rescuer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rescuer not found")
    rescuer.is_verified = payload.is_verified
    rescuer.verified_by = admin.id if payload.is_verified else None
    record_dpdp_audit(
        db,
        action="rescuer_verification_updated",
        resource_type="verified_rescuer",
        resource_id=str(rescuer.id),
        actor_user_id=admin.id,
        details={"is_verified": payload.is_verified},
    )
    db.commit()
    db.refresh(rescuer)
    return VerifiedRescuerRead.model_validate(rescuer)


@router.post("/alerts/subscribe")
def subscribe_seasonal_alerts(
    payload: SeasonalAlertSubscribeRequest,
    db: Session = Depends(get_db),
) -> dict:
    """DPDP-compliant explicit opt-in for seasonal/monsoon district snakebite prevention alerts."""
    if not payload.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit opt-in consent_given=true is required for seasonal alerts under DPDP rules.",
        )
    clean_phone = payload.phone.strip()
    existing = db.scalar(select(SeasonalAlertSubscription).where(SeasonalAlertSubscription.phone == clean_phone))
    if existing:
        existing.district = payload.district.strip()
        existing.cell_id = payload.cell_id
        existing.preferred_language = payload.preferred_language
        existing.is_opted_in = True
        existing.opted_out_at = None
        sub = existing
    else:
        sub = SeasonalAlertSubscription(
            phone=clean_phone,
            district=payload.district.strip(),
            cell_id=payload.cell_id,
            preferred_language=payload.preferred_language,
            is_opted_in=True,
        )
        db.add(sub)
        db.flush()

    record_dpdp_audit(
        db,
        action="seasonal_alert_opt_in",
        resource_type="seasonal_alert_subscription",
        resource_id=str(sub.id),
        details={"district": sub.district, "lang": sub.preferred_language},
    )
    db.commit()
    return {
        "status": "subscribed",
        "district": sub.district,
        "cell_id": sub.cell_id,
        "preferred_language": sub.preferred_language,
    }


@router.post("/alerts/unsubscribe")
def unsubscribe_seasonal_alerts(
    payload: SeasonalAlertUnsubscribeRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Instant opt-out for seasonal SMS alerts."""
    clean_phone = payload.phone.strip()
    sub = db.scalar(select(SeasonalAlertSubscription).where(SeasonalAlertSubscription.phone == clean_phone))
    if sub:
        sub.is_opted_in = False
        sub.opted_out_at = datetime.now(UTC)
        record_dpdp_audit(
            db,
            action="seasonal_alert_opt_out",
            resource_type="seasonal_alert_subscription",
            resource_id=str(sub.id),
            details={"district": sub.district},
        )
        db.commit()
    return {"status": "unsubscribed"}


@router.post("/alerts/send")
def send_seasonal_alert_blast(
    payload: SeasonalAlertSendRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Admin-only dispatch of prevention alerts to opted-in subscribers in a high-risk district/cell."""
    stmt = select(SeasonalAlertSubscription).where(
        SeasonalAlertSubscription.is_opted_in.is_(True),
        SeasonalAlertSubscription.district.ilike(f"%{payload.district.strip()}%"),
    )
    if payload.cell_id:
        stmt = stmt.where(SeasonalAlertSubscription.cell_id == payload.cell_id)
    subs = list(db.scalars(stmt).all())

    sms = get_sms_provider()
    delivered = 0
    for s in subs:
        res = sms.send_sms(s.phone, f"SnakeSense Alert ({s.district}): {payload.message} Reply STOP to opt out.")
        if res.delivered:
            delivered += 1

    record_dpdp_audit(
        db,
        action="seasonal_alert_dispatch",
        resource_type="seasonal_alert_blast",
        resource_id=payload.district.strip(),
        actor_user_id=admin.id,
        details={"matched_subscribers": len(subs), "delivered": delivered, "cell_id": payload.cell_id},
    )
    db.commit()
    return {
        "district": payload.district.strip(),
        "matched_subscribers": len(subs),
        "delivered": delivered,
        "provider": "mocked_or_configured_sms",
    }
