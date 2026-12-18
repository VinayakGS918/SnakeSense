import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dispatch import record_dpdp_audit
from app.core.security import create_incident_access_token
from app.core.sms import build_incident_sms_payload, get_sms_provider
from app.models.hospital import Hospital
from app.models.incident import Incident, IncidentEvent, IncidentStatus
from app.schemas.incident import (
    HandoverCardResponse,
    IncidentCreate,
    IncidentCreatedResponse,
    IncidentEventRead,
    IncidentRead,
    IncidentStatusUpdate,
)
from app.services.hospital_ranking import haversine_km, rank_nearby_hospitals

NEURO_SYMPTOMS = {"ptosis_drooping_eyelids", "breathing_difficulty", "slurred_speech", "difficulty_swallowing"}
BLEEDING_SYMPTOMS = {"bleeding"}
LOCAL_SEVERE_SYMPTOMS = {"swelling", "severe_pain"}


def derive_severity_flags(symptoms: list[str]) -> list[str]:
    """Derive purely informational severity flags from ticked symptoms (never prescribes treatment)."""
    sym_set = {s.lower().strip() for s in symptoms}
    flags: list[str] = []
    if sym_set & {"ptosis_drooping_eyelids", "slurred_speech", "difficulty_swallowing"}:
        flags.append("neurological_signs_reported")
    if "breathing_difficulty" in sym_set:
        flags.append("respiratory_distress_reported")
    if sym_set & BLEEDING_SYMPTOMS:
        flags.append("bleeding_signs_reported")
    if sym_set & LOCAL_SEVERE_SYMPTOMS:
        flags.append("local_swelling_or_pain_reported")
    return flags


def _generate_reference_code() -> str:
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    rand_part = secrets.token_hex(2).upper()
    return f"SS-{date_part}-{rand_part}"


def to_incident_read(incident: Incident, hospital_name: str | None = None) -> IncidentRead:
    resolved_hosp_name = hospital_name
    if resolved_hosp_name is None and incident.assigned_hospital is not None:
        resolved_hosp_name = incident.assigned_hospital.name
    return IncidentRead(
        id=incident.id,
        reference_code=incident.reference_code,
        assigned_hospital_id=incident.assigned_hospital_id,
        assigned_hospital_name=resolved_hosp_name,
        reported_at=incident.reported_at,
        latitude=incident.latitude,
        longitude=incident.longitude,
        location_source=incident.location_source,
        location_label=incident.location_label,
        victim_age_band=incident.victim_age_band,
        reported_by_role=incident.reported_by_role,
        symptoms=incident.symptoms or [],
        symptom_timeline=incident.symptom_timeline or [],
        severity_flags=incident.severity_flags or [],
        bite_time_minutes_ago=incident.bite_time_minutes_ago,
        notes=incident.notes,
        callback_phone=incident.callback_phone,
        consent_given=incident.consent_given,
        consent_timestamp=incident.consent_timestamp,
        retention_expires_at=incident.retention_expires_at,
        status=incident.status,
        pre_alert_sent_at=incident.pre_alert_sent_at,
        sms_fallback_payload=incident.sms_fallback_payload,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        events=[IncidentEventRead.model_validate(ev) for ev in (incident.events or [])],
    )


def create_incident(
    db: Session,
    payload: IncidentCreate,
    actor_user_id: uuid.UUID | None = None,
) -> IncidentCreatedResponse:
    settings = get_settings()
    now = datetime.now(UTC)

    target_hospital: Hospital | None = None
    eta_minutes: int | None = None
    if payload.assigned_hospital_id is not None:
        target_hospital = db.get(Hospital, payload.assigned_hospital_id)
        if target_hospital is not None:
            dist = haversine_km(
                payload.latitude, payload.longitude, target_hospital.latitude, target_hospital.longitude
            )
            eta_minutes = max(2, round(((dist * 1.25) / 40.0) * 60.0))
    if target_hospital is None:
        ranked = rank_nearby_hospitals(
            db,
            latitude=payload.latitude,
            longitude=payload.longitude,
            symptoms=payload.symptoms,
            limit=1,
            now=now,
        )
        if ranked:
            target_hospital = db.get(Hospital, ranked[0].id)
            eta_minutes = ranked[0].eta_minutes

    timeline = [
        {"symptom": entry.symptom, "recorded_at": entry.recorded_at.isoformat()}
        for entry in sorted(payload.symptom_timeline, key=lambda x: x.recorded_at)
    ]
    if not timeline and payload.symptoms:
        timeline = [{"symptom": s, "recorded_at": now.isoformat()} for s in payload.symptoms]

    merged_symptoms = list(dict.fromkeys([*payload.symptoms, *(e["symptom"] for e in timeline)]))
    severity_flags = derive_severity_flags(merged_symptoms)

    ref_code = _generate_reference_code()
    sms_payload = build_incident_sms_payload(
        reference_code=ref_code,
        lat=payload.latitude,
        lon=payload.longitude,
        victim_age_band=payload.victim_age_band,
        symptoms=merged_symptoms,
        location_label=payload.location_label,
        severity_flags=severity_flags,
        eta_minutes=eta_minutes,
        bite_time_minutes_ago=payload.bite_time_minutes_ago,
        hospital_name=target_hospital.name if target_hospital else None,
    )

    incident = Incident(
        reference_code=ref_code,
        reported_by_user_id=actor_user_id,
        assigned_hospital_id=target_hospital.id if target_hospital else None,
        reported_at=now,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location=(payload.latitude, payload.longitude),
        location_source=payload.location_source,
        location_label=payload.location_label,
        victim_age_band=payload.victim_age_band,
        reported_by_role=payload.reported_by_role,
        symptoms=merged_symptoms,
        symptom_timeline=timeline,
        severity_flags=severity_flags,
        bite_time_minutes_ago=payload.bite_time_minutes_ago,
        notes=payload.notes,
        callback_phone=payload.callback_phone,
        consent_given=payload.consent_given,
        consent_timestamp=now if payload.consent_given else None,
        retention_expires_at=now + timedelta(days=settings.DATA_RETENTION_DAYS),
        status=IncidentStatus.REPORTED,
        sms_fallback_payload=sms_payload,
    )
    db.add(incident)
    db.flush()

    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type="created",
            old_status=None,
            new_status=IncidentStatus.REPORTED.value,
            actor_user_id=actor_user_id,
            details={
                "location_source": payload.location_source,
                "reported_by_role": payload.reported_by_role,
                "severity_flags": severity_flags,
                "eta_minutes": eta_minutes,
                "assigned_hospital_id": str(target_hospital.id) if target_hospital else None,
            },
        )
    )
    record_dpdp_audit(
        db,
        action="incident_created",
        resource_type="incident",
        resource_id=str(incident.id),
        actor_user_id=actor_user_id,
        details={"consent_given": payload.consent_given, "reported_by_role": payload.reported_by_role},
    )

    pre_alert_delivered = False
    pre_alert_provider: str | None = None

    if payload.send_pre_alert and target_hospital is not None:
        sms_target = (
            target_hospital.sms_alert_number
            or target_hospital.phone_emergency
            or settings.EMERGENCY_DISPATCH_SMS
        )
        if sms_target:
            sms_res = get_sms_provider().send_sms(sms_target, sms_payload)
            pre_alert_delivered = sms_res.delivered
            pre_alert_provider = sms_res.provider
            if sms_res.delivered:
                incident.pre_alert_sent_at = now
                incident.status = IncidentStatus.HOSPITAL_NOTIFIED
                db.add(
                    IncidentEvent(
                        incident_id=incident.id,
                        event_type="pre_alert_sent",
                        old_status=IncidentStatus.REPORTED.value,
                        new_status=IncidentStatus.HOSPITAL_NOTIFIED.value,
                        actor_user_id=actor_user_id,
                        details={
                            "hospital_id": str(target_hospital.id),
                            "hospital_name": target_hospital.name,
                            "provider": sms_res.provider,
                            "recipient": sms_res.recipient,
                            "severity_flags": severity_flags,
                            "eta_minutes": eta_minutes,
                            "bite_time_minutes_ago": payload.bite_time_minutes_ago,
                        },
                    )
                )

    db.commit()
    db.refresh(incident)

    reporter_token = create_incident_access_token(str(incident.id))
    return IncidentCreatedResponse(
        incident=to_incident_read(
            incident, hospital_name=target_hospital.name if target_hospital else None
        ),
        reporter_token=reporter_token,
        pre_alert_delivered=pre_alert_delivered,
        pre_alert_provider=pre_alert_provider,
        sms_fallback_payload=sms_payload,
        eta_minutes=eta_minutes,
    )


def send_hospital_pre_alert(
    db: Session,
    incident: Incident,
    hospital: Hospital,
    actor_user_id: uuid.UUID | None,
    message_override: str | None = None,
) -> tuple[bool, str, Incident]:
    settings = get_settings()
    now = datetime.now(UTC)
    recipient = (
        hospital.sms_alert_number or hospital.phone_emergency or settings.EMERGENCY_DISPATCH_SMS
    )
    dist = haversine_km(incident.latitude, incident.longitude, hospital.latitude, hospital.longitude)
    eta_minutes = max(2, round(((dist * 1.25) / 40.0) * 60.0))
    body = message_override or incident.sms_fallback_payload or build_incident_sms_payload(
        incident.reference_code,
        incident.latitude,
        incident.longitude,
        incident.victim_age_band,
        incident.symptoms or [],
        incident.location_label,
        severity_flags=incident.severity_flags or [],
        eta_minutes=eta_minutes,
        bite_time_minutes_ago=incident.bite_time_minutes_ago,
        hospital_name=hospital.name,
    )

    sms_res = get_sms_provider().send_sms(recipient, body)
    old_status = incident.status.value
    if incident.assigned_hospital_id != hospital.id:
        incident.assigned_hospital_id = hospital.id
    if sms_res.delivered:
        incident.pre_alert_sent_at = now
        if incident.status == IncidentStatus.REPORTED:
            incident.status = IncidentStatus.HOSPITAL_NOTIFIED

    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type="pre_alert_sent",
            old_status=old_status,
            new_status=incident.status.value,
            actor_user_id=actor_user_id,
            details={
                "hospital_id": str(hospital.id),
                "hospital_name": hospital.name,
                "provider": sms_res.provider,
                "delivered": sms_res.delivered,
                "severity_flags": incident.severity_flags or [],
                "eta_minutes": eta_minutes,
                "error": sms_res.error,
            },
        )
    )
    incident.updated_at = now
    db.commit()
    db.refresh(incident)
    return sms_res.delivered, sms_res.provider, incident


def update_incident_status(
    db: Session,
    incident: Incident,
    payload: IncidentStatusUpdate,
    actor_user_id: uuid.UUID | None,
) -> Incident:
    now = datetime.now(UTC)
    old_status = incident.status.value
    incident.status = payload.status
    incident.updated_at = now

    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type="status_changed",
            old_status=old_status,
            new_status=payload.status.value,
            actor_user_id=actor_user_id,
            details={"notes": payload.notes} if payload.notes else {},
        )
    )
    db.commit()
    db.refresh(incident)
    return incident


def build_handover_card(incident: Incident) -> HandoverCardResponse:
    hosp_name = incident.assigned_hospital.name if incident.assigned_hospital else None
    timeline = sorted(
        incident.symptom_timeline or [],
        key=lambda x: str(x.get("recorded_at", "")),
    )
    sym_lines = [f"- {e.get('recorded_at', '')}: {e.get('symptom', '')}" for e in timeline]
    flags_txt = ", ".join(incident.severity_flags or []) or "none flagged"
    summary = (
        f"SNAKESENSE PRE-ARRIVAL HANDOVER [{incident.reference_code}]\n"
        f"Age: {incident.victim_age_band} | Reported by: {incident.reported_by_role}\n"
        f"Bite time (mins ago): {incident.bite_time_minutes_ago if incident.bite_time_minutes_ago is not None else 'unknown'}\n"
        f"Informational Flags: {flags_txt}\n"
        f"Destination: {hosp_name or 'Nearest Hospital'}\n"
        f"Chronological Symptoms:\n" + ("\n".join(sym_lines) if sym_lines else "- None recorded")
    )
    return HandoverCardResponse(
        reference_code=incident.reference_code,
        reported_at=incident.reported_at,
        victim_age_band=incident.victim_age_band,
        reported_by_role=incident.reported_by_role,
        bite_time_minutes_ago=incident.bite_time_minutes_ago,
        severity_flags=incident.severity_flags or [],
        chronological_symptoms=timeline,
        assigned_hospital_name=hosp_name,
        status=incident.status.value,
        handover_summary_text=summary,
        disclaimer=(
            "Informational pre-arrival handover only. SnakeSense does not prescribe antivenom; "
            "clinical assessment and treatment decisions rest solely with the treating physician."
        ),
    )


def withdraw_incident_consent(
    db: Session,
    incident: Incident,
    actor_user_id: uuid.UUID | None,
) -> Incident:
    """DPDP Act compliance: minimize/anonymize personal identifiers on consent withdrawal."""
    now = datetime.now(UTC)
    incident.consent_given = False
    incident.callback_phone = None
    incident.notes = "[ERASED PER DPDP CONSENT WITHDRAWAL]"
    incident.location_label = "Anonymized cell"
    # Coarsen coordinates to 0.1 degree grid cell (~11km)
    coarse_lat = round(incident.latitude, 1)
    coarse_lon = round(incident.longitude, 1)
    incident.latitude = coarse_lat
    incident.longitude = coarse_lon
    incident.location = (coarse_lat, coarse_lon)
    incident.sms_fallback_payload = None
    incident.updated_at = now

    record_dpdp_audit(
        db,
        action="consent_withdrawn_and_anonymized",
        resource_type="incident",
        resource_id=str(incident.id),
        actor_user_id=actor_user_id,
        details={"reference_code": incident.reference_code},
    )
    db.commit()
    db.refresh(incident)
    return incident
