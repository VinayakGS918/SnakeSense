"""Phase C Data Quality, Accountability, Case Outcomes, Expiry Redistribution & Gov Reporting APIs."""

from __future__ import annotations

import csv
import io
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.core.dispatch import record_dpdp_audit
from app.core.redis_client import cache_client
from app.core.security import create_access_token, decode_access_token
from app.core.sms import get_sms_provider
from app.models.hospital import Hospital
from app.models.incident import Incident
from app.models.outcome import CaseOutcome
from app.models.user import User, UserRole
from app.schemas.hospital import HospitalCreate, HospitalRead
from app.schemas.outcome import CaseOutcomeCreate, CaseOutcomeRead
from app.services.hospital_ranking import haversine_km
from app.services.stock_service import verify_hospital_stock_now

router = APIRouter(tags=["Phase C Accountability & Reporting"])


class HospitalApprovalUpdate(BaseModel):
    approval_status: str = Field(pattern="^(approved|pending|rejected)$")
    is_demo_record: bool = False


class TransferProposalRequest(BaseModel):
    from_hospital_id: uuid.UUID
    to_hospital_id: uuid.UUID
    suggested_vials: int = Field(ge=1, le=500)
    reason: str = Field(min_length=4, max_length=300)


def _compute_reliability(hosp: Hospital) -> float:
    prompts = int(hosp.verification_prompts_sent or 0)
    confirms = int(hosp.verification_confirmations or 0)
    if prompts == 0:
        return round(float(hosp.reliability_score or 1.0), 2)
    return round(min(1.0, max(0.1, confirms / max(1, prompts))), 2)


def _build_minimal_pdf(title: str, lines: list[str]) -> bytes:
    """Generate a lightweight, valid binary PDF document without external binary dependencies."""
    escaped_lines = []
    y = 760
    safe_title = title.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    escaped_lines.append(f"BT /F1 14 Tf 40 {y} Td ({safe_title}) Tj ET")
    y -= 26
    for raw in lines[:38]:
        clean = raw.encode("ascii", "replace").decode("ascii")
        clean = clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        escaped_lines.append(f"BT /F1 9 Tf 40 {y} Td ({clean}) Tj ET")
        y -= 16
        if y < 50:
            break

    stream_content = "\n".join(escaped_lines).encode("ascii")
    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
        + stream_content
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


@router.post("/hospitals/onboard", response_model=HospitalRead, status_code=status.HTTP_201_CREATED)
def staff_onboard_hospital(
    payload: HospitalCreate,
    user: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> HospitalRead:
    """Allow hospital staff onboarding submissions; held as 'pending' until approved by an admin."""
    is_admin = user.role == UserRole.ADMIN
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
        approval_status="approved" if is_admin else "pending",
        is_demo_record=False,
    )
    db.add(hospital)
    db.flush()
    record_dpdp_audit(
        db,
        action="hospital_onboard_submitted",
        resource_type="hospital",
        resource_id=str(hospital.id),
        actor_user_id=user.id,
        details={"approval_status": hospital.approval_status},
    )
    db.commit()
    db.refresh(hospital)
    cache_client.delete_prefix("nearby:")
    return HospitalRead.model_validate(hospital)


@router.patch("/hospitals/{hospital_id}/approve", response_model=HospitalRead)
def approve_or_flag_hospital(
    hospital_id: uuid.UUID,
    payload: HospitalApprovalUpdate,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> HospitalRead:
    """Admin-only approval/rejection and demo-record hiding for hospital onboarding."""
    hosp = db.get(Hospital, hospital_id)
    if hosp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")
    hosp.approval_status = payload.approval_status
    hosp.is_demo_record = payload.is_demo_record
    hosp.updated_at = datetime.now(UTC)
    record_dpdp_audit(
        db,
        action="hospital_approval_updated",
        resource_type="hospital",
        resource_id=str(hosp.id),
        actor_user_id=admin.id,
        details={"approval_status": payload.approval_status, "is_demo_record": payload.is_demo_record},
    )
    db.commit()
    db.refresh(hosp)
    cache_client.delete_prefix("nearby:")
    return HospitalRead.model_validate(hosp)


@router.get("/admin/hospitals/accountability")
def list_hospital_accountability(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Admin accountability console: reliability scores, >24h stale flags, pending onboarding, and duplicate flags."""
    settings = get_settings()
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=settings.STOCK_FRESHNESS_HOURS)
    hospitals = list(db.scalars(select(Hospital).order_by(Hospital.name.asc())).all())

    rows = []
    duplicate_warnings = []
    for i, h in enumerate(hospitals):
        last_conf = h.last_confirmed_at
        if last_conf is not None and last_conf.tzinfo is None:
            last_conf = last_conf.replace(tzinfo=UTC)
        is_stale_over_24h = last_conf is None or last_conf < cutoff

        # Flag potential geographic/name duplicates among active hospitals
        for other in hospitals[i + 1 :]:
            if h.district.lower() == other.district.lower():
                dist_km = haversine_km(h.latitude, h.longitude, other.latitude, other.longitude)
                if dist_km < 0.25 or h.name.strip().lower() == other.name.strip().lower():
                    duplicate_warnings.append(
                        f"Possible duplicate: '{h.name}' and '{other.name}' ({dist_km:.2f} km apart in {h.district})"
                    )

        rows.append(
            {
                "id": str(h.id),
                "name": h.name,
                "district": h.district,
                "approval_status": h.approval_status,
                "is_demo_record": h.is_demo_record,
                "is_stale_over_24h": is_stale_over_24h,
                "last_confirmed_at": last_conf.isoformat() if last_conf else None,
                "verification_prompts_sent": int(h.verification_prompts_sent or 0),
                "verification_confirmations": int(h.verification_confirmations or 0),
                "reliability_score": _compute_reliability(h),
                "phone_primary": h.phone_primary,
            }
        )

    return {
        "freshness_threshold_hours": settings.STOCK_FRESHNESS_HOURS,
        "hospitals": rows,
        "duplicate_warnings": duplicate_warnings,
    }


@router.post("/admin/stock/send-verification-prompts")
def trigger_stale_stock_verification_loop(
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Scheduled/manual verification loop prompting hospitals with >24h stale stock via SMS/WhatsApp-style link."""
    settings = get_settings()
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=settings.STOCK_FRESHNESS_HOURS)
    hospitals = list(
        db.scalars(
            select(Hospital).where(Hospital.is_active.is_(True), Hospital.approval_status == "approved")
        ).all()
    )

    sms = get_sms_provider()
    sent_items = []
    for h in hospitals:
        last_conf = h.last_confirmed_at
        if last_conf is not None and last_conf.tzinfo is None:
            last_conf = last_conf.replace(tzinfo=UTC)
        if last_conf is not None and last_conf >= cutoff:
            continue

        target_num = h.sms_alert_number or h.phone_primary
        confirm_token = create_access_token(
            subject=str(h.id),
            role="stock_verify_link",
            extra={"purpose": "stock_confirm"},
        )
        msg = (
            f"SnakeSense Stock Check ({h.name}): Antivenom count is unverified >{settings.STOCK_FRESHNESS_HOURS}h. "
            f"Confirm counts at /verify-stock?token={confirm_token} (API: /api/v1/admin/stock/confirm-link?token={confirm_token})"
        )
        res = sms.send_sms(target_num, msg)
        h.verification_prompts_sent = int(h.verification_prompts_sent or 0) + 1
        h.reliability_score = _compute_reliability(h)
        sent_items.append(
            {
                "hospital_id": str(h.id),
                "hospital_name": h.name,
                "delivered": res.delivered,
                "confirm_token": confirm_token,
            }
        )

    record_dpdp_audit(
        db,
        action="stock_verification_prompts_sent",
        resource_type="stock_loop",
        resource_id=str(now.date()),
        actor_user_id=admin.id,
        details={"prompts_sent": len(sent_items)},
    )
    db.commit()
    return {"prompts_sent": len(sent_items), "targets": sent_items}


@router.post("/admin/stock/confirm-link")
def confirm_stock_via_signed_link(
    token: str = Query(..., min_length=10),
    db: Session = Depends(get_db),
) -> dict:
    """Confirm stock counts via signed SMS/WhatsApp verification link token."""
    try:
        claims = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired link token") from exc

    if claims.get("role") != "stock_verify_link" or claims.get("purpose") != "stock_confirm":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token is not a stock verification link")

    hosp_id = uuid.UUID(claims["sub"])
    hospital = db.get(Hospital, hosp_id)
    if hospital is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")

    dashboard = verify_hospital_stock_now(db, hospital, hosp_id)
    cache_client.delete_prefix("nearby:")
    return {
        "status": "stock_confirmed",
        "hospital_id": str(hospital.id),
        "hospital_name": hospital.name,
        "reliability_score": hospital.reliability_score,
        "fresh_valid_vials": dashboard.fresh_valid_vials,
    }


@router.post("/incidents/{incident_id}/outcome", response_model=CaseOutcomeRead, status_code=status.HTTP_201_CREATED)
def record_anonymized_case_outcome(
    incident_id: uuid.UUID,
    payload: CaseOutcomeCreate,
    user: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> CaseOutcomeRead:
    """Record anonymized case outcome (feeds demand forecasting & risk mapping without exposing victim PII)."""
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    if user.role == UserRole.HOSPITAL_STAFF and incident.assigned_hospital_id != user.hospital_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Assigned hospital access required")

    hosp = db.get(Hospital, incident.assigned_hospital_id) if incident.assigned_hospital_id else None
    district_name = hosp.district if hosp else "Bengaluru Urban"

    existing = db.scalar(select(CaseOutcome).where(CaseOutcome.incident_id == incident_id))
    if existing:
        existing.arrival_delay_minutes = payload.arrival_delay_minutes
        existing.outcome = payload.outcome
        existing.complications = payload.complications
        existing.asv_reaction = payload.asv_reaction
        existing.vials_used = payload.vials_used
        outcome_obj = existing
    else:
        outcome_obj = CaseOutcome(
            incident_id=incident.id,
            hospital_id=incident.assigned_hospital_id,
            district=district_name,
            arrival_delay_minutes=payload.arrival_delay_minutes,
            outcome=payload.outcome,
            complications=payload.complications,
            asv_reaction=payload.asv_reaction,
            vials_used=payload.vials_used,
            recorded_by_user_id=user.id,
        )
        db.add(outcome_obj)

    db.flush()
    record_dpdp_audit(
        db,
        action="anonymized_case_outcome_recorded",
        resource_type="case_outcome",
        resource_id=str(outcome_obj.id),
        actor_user_id=user.id,
        details={"district": district_name, "outcome": payload.outcome},
    )
    db.commit()
    db.refresh(outcome_obj)
    return CaseOutcomeRead.model_validate(outcome_obj)


@router.get("/outcomes/summary")
def get_anonymized_outcomes_summary(
    _staff: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Aggregated zero-PII clinical outcome statistics by district."""
    outcomes = list(db.scalars(select(CaseOutcome)).all())
    by_district: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "recovered": 0, "referred": 0, "deceased": 0, "asv_reactions": 0, "total_vials_used": 0}
    )
    for o in outcomes:
        d = by_district[o.district]
        d["count"] += 1
        if o.outcome in ("recovered", "referred", "deceased"):
            d[o.outcome] += 1
        if o.asv_reaction:
            d["asv_reactions"] += 1
        d["total_vials_used"] += int(o.vials_used or 0)

    return {
        "total_outcomes": len(outcomes),
        "by_district": dict(by_district),
        "privacy_notice": "Strictly anonymized district aggregates only — zero victim names, phones, or coordinates.",
    }


@router.post("/admin/redistribution/propose-transfer")
def approve_redistribution_proposal(
    payload: TransferProposalRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    """Record a human-approved stock transfer proposal and notify donor/receiver hospital coordinators."""
    from_h = db.get(Hospital, payload.from_hospital_id)
    to_h = db.get(Hospital, payload.to_hospital_id)
    if from_h is None or to_h is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")

    sms = get_sms_provider()
    sms.send_sms(
        from_h.sms_alert_number or from_h.phone_primary,
        f"SnakeSense Transfer Proposal: Review transferring {payload.suggested_vials} vials "
        f"to {to_h.name}. Reason: {payload.reason}",
    )
    sms.send_sms(
        to_h.sms_alert_number or to_h.phone_primary,
        f"SnakeSense Incoming Transfer Proposal: {payload.suggested_vials} vials proposed from {from_h.name}.",
    )
    record_dpdp_audit(
        db,
        action="redistribution_proposal_logged",
        resource_type="stock_transfer_proposal",
        resource_id=f"{from_h.id}->{to_h.id}",
        actor_user_id=admin.id,
        details={"suggested_vials": payload.suggested_vials, "reason": payload.reason},
    )
    db.commit()
    return {
        "status": "proposal_logged_for_human_execution",
        "from_hospital": from_h.name,
        "to_hospital": to_h.name,
        "suggested_vials": payload.suggested_vials,
    }


def _aggregate_district_summary(db: Session) -> list[dict]:
    settings = get_settings()
    now = datetime.now(UTC)
    today = now.date()
    cutoff_24h = now - timedelta(hours=settings.STOCK_FRESHNESS_HOURS)
    soon_90d = today + timedelta(days=90)

    hospitals = list(
        db.scalars(
            select(Hospital)
            .where(Hospital.is_active.is_(True), Hospital.approval_status == "approved", Hospital.is_demo_record.is_(False))
            .options(selectinload(Hospital.stock_batches))
        ).all()
    )
    outcomes = list(db.scalars(select(CaseOutcome)).all())
    incidents = list(db.scalars(select(Incident)).all())

    hosp_district_map = {h.id: h.district for h in hospitals}
    buckets: dict[str, dict] = defaultdict(
        lambda: {
            "district": "",
            "approved_hospitals": 0,
            "stale_over_24h": 0,
            "valid_vials": 0,
            "expiring_within_90d_vials": 0,
            "incidents_logged": 0,
            "outcomes_recorded": 0,
            "recovered": 0,
            "asv_reactions": 0,
            "_delays": [],
        }
    )

    for h in hospitals:
        b = buckets[h.district]
        b["district"] = h.district
        b["approved_hospitals"] += 1
        lc = h.last_confirmed_at
        if lc is not None and lc.tzinfo is None:
            lc = lc.replace(tzinfo=UTC)
        if lc is None or lc < cutoff_24h:
            b["stale_over_24h"] += 1
        for batch in h.stock_batches:
            if batch.expiry_date >= today and batch.quantity > 0:
                b["valid_vials"] += batch.quantity
                if batch.expiry_date <= soon_90d:
                    b["expiring_within_90d_vials"] += batch.quantity

    for inc in incidents:
        d = hosp_district_map.get(inc.assigned_hospital_id or uuid.UUID(int=0), "Unassigned / Other")
        buckets[d]["district"] = d
        buckets[d]["incidents_logged"] += 1

    for o in outcomes:
        b = buckets[o.district]
        b["district"] = o.district
        b["outcomes_recorded"] += 1
        if o.outcome == "recovered":
            b["recovered"] += 1
        if o.asv_reaction:
            b["asv_reactions"] += 1
        if o.arrival_delay_minutes is not None:
            b["_delays"].append(o.arrival_delay_minutes)

    summary = []
    for row in buckets.values():
        delays = row.pop("_delays")
        row["mean_arrival_delay_min"] = round(sum(delays) / len(delays), 1) if delays else 0.0
        summary.append(row)
    return sorted(summary, key=lambda r: r["district"])


@router.get("/admin/reports/summary.csv")
def export_government_summary_csv(
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    """Admin-only privacy-safe CSV district summary for public health officers (zero PII)."""
    rows = _aggregate_district_summary(db)
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "district",
            "approved_hospitals",
            "stale_over_24h",
            "valid_vials",
            "expiring_within_90d_vials",
            "incidents_logged",
            "outcomes_recorded",
            "recovered",
            "asv_reactions",
            "mean_arrival_delay_min",
        ],
    )
    writer.writeheader()
    for r in rows:
        writer.writerow(r)

    record_dpdp_audit(
        db,
        action="government_csv_report_exported",
        resource_type="district_report",
        resource_id="summary.csv",
        actor_user_id=admin.id,
        details={"districts": len(rows)},
    )
    db.commit()
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="snakesense_district_summary.csv"'},
    )


@router.get("/admin/reports/summary.pdf")
def export_government_summary_pdf(
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    """Admin-only privacy-safe PDF district summary for public health officers (zero PII)."""
    rows = _aggregate_district_summary(db)
    lines = [
        f"Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} | Anonymized District Aggregates Only (Zero PII)",
        "Notice: Regions without sufficient real outcomes use synthetic baseline estimates.",
        "--------------------------------------------------------------------------------",
        "District | Hosp (Stale) | Valid Vials (Exp<=90d) | Incidents | Outcomes | Mean Delay",
    ]
    for r in rows:
        lines.append(
            f"{r['district']} | {r['approved_hospitals']} ({r['stale_over_24h']}) | "
            f"{r['valid_vials']} ({r['expiring_within_90d_vials']}) | {r['incidents_logged']} | "
            f"{r['outcomes_recorded']} | {r['mean_arrival_delay_min']}m"
        )
    pdf_bytes = _build_minimal_pdf("SnakeSense Government Health Officer District Summary", lines)
    record_dpdp_audit(
        db,
        action="government_pdf_report_exported",
        resource_type="district_report",
        resource_id="summary.pdf",
        actor_user_id=admin.id,
        details={"districts": len(rows)},
    )
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="snakesense_district_summary.pdf"'},
    )
