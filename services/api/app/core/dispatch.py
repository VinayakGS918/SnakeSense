"""Pluggable 108 Ambulance Dispatch Adapter & DPDP Audit Logging."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.dispatch_dpdp import AmbulanceDispatch, DPDPAuditLog
from app.models.hospital import Hospital
from app.models.incident import Incident, IncidentEvent


@dataclass
class DispatchResult:
    adapter_name: str
    status: str  # "dispatched" | "failed"
    response_payload: dict[str, Any]


class AmbulanceDispatchAdapter(Protocol):
    name: str

    def dispatch(self, payload: dict[str, Any]) -> DispatchResult: ...


class Mock108DispatchAdapter:
    """Mock 108 emergency dispatch adapter for local/dev until live state 108 API is integrated."""

    name = "mock_108"

    def dispatch(self, payload: dict[str, Any]) -> DispatchResult:
        ticket_id = f"108-MOCK-{uuid.uuid4().hex[:8].upper()}"
        return DispatchResult(
            adapter_name=self.name,
            status="dispatched",
            response_payload={
                "mock": True,
                "dispatch_ticket_id": ticket_id,
                "message": "Mock 108 dispatch logged (no live state 108 API configured).",
                "received_at": datetime.now(UTC).isoformat(),
            },
        )


class Webhook108DispatchAdapter:
    """HTTP webhook adapter for integrating an external 108 dispatch gateway."""

    name = "webhook_108"

    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url

    def dispatch(self, payload: dict[str, Any]) -> DispatchResult:
        if not self.webhook_url:
            return DispatchResult(
                adapter_name=self.name,
                status="failed",
                response_payload={"error": "DISPATCH_108_WEBHOOK_URL is not configured"},
            )
        try:
            resp = httpx.post(self.webhook_url, json=payload, timeout=5.0)
            resp.raise_for_status()
            return DispatchResult(
                adapter_name=self.name,
                status="dispatched",
                response_payload=resp.json() if resp.content else {"status": "accepted"},
            )
        except Exception as exc:
            return DispatchResult(
                adapter_name=self.name,
                status="failed",
                response_payload={"error": str(exc)},
            )


def get_dispatch_adapter() -> AmbulanceDispatchAdapter:
    settings = get_settings()
    if settings.DISPATCH_108_MODE == "webhook":
        return Webhook108DispatchAdapter(settings.DISPATCH_108_WEBHOOK_URL)
    return Mock108DispatchAdapter()


def record_dpdp_audit(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: str,
    actor_user_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        DPDPAuditLog(
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
        )
    )


def dispatch_108_for_incident(
    db: Session,
    incident: Incident,
    hospital: Hospital | None,
    actor_user_id: uuid.UUID | None = None,
) -> AmbulanceDispatch:
    """Send incident coordinates, severity flags, and assigned hospital to 108 adapter and log attempt."""
    request_payload = {
        "incident_reference": incident.reference_code,
        "latitude": incident.latitude,
        "longitude": incident.longitude,
        "location_source": incident.location_source,
        "location_label": incident.location_label,
        "victim_age_band": incident.victim_age_band,
        "reported_by_role": incident.reported_by_role,
        "symptoms": incident.symptoms or [],
        "severity_flags": incident.severity_flags or [],
        "bite_time_minutes_ago": incident.bite_time_minutes_ago,
        "assigned_hospital": (
            {
                "id": str(hospital.id),
                "name": hospital.name,
                "district": hospital.district,
                "phone_emergency": hospital.phone_emergency,
            }
            if hospital
            else None
        ),
    }
    adapter = get_dispatch_adapter()
    result = adapter.dispatch(request_payload)

    row = AmbulanceDispatch(
        incident_id=incident.id,
        hospital_id=hospital.id if hospital else None,
        adapter_name=result.adapter_name,
        status=result.status,
        request_payload=request_payload,
        response_payload=result.response_payload,
    )
    db.add(row)
    db.add(
        IncidentEvent(
            incident_id=incident.id,
            event_type="ambulance_108_requested",
            old_status=incident.status.value,
            new_status=incident.status.value,
            actor_user_id=actor_user_id,
            details={
                "adapter": result.adapter_name,
                "status": result.status,
                "ticket": result.response_payload.get("dispatch_ticket_id"),
            },
        )
    )
    record_dpdp_audit(
        db,
        action="dispatch_108",
        resource_type="incident",
        resource_id=str(incident.id),
        actor_user_id=actor_user_id,
        details={"adapter": result.adapter_name, "status": result.status},
    )
    db.commit()
    db.refresh(row)
    return row
