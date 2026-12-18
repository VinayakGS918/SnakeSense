"""Twilio-compatible missed-call / IVR fallback webhook returning top 3 hospitals via SMS."""

from __future__ import annotations

from html import escape

from fastapi import APIRouter, Depends, Form, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dispatch import record_dpdp_audit
from app.core.sms import get_sms_provider
from app.services.hospital_ranking import rank_nearby_hospitals

router = APIRouter(prefix="/webhooks/ivr", tags=["IVR & Missed-Call Fallback"])

# Representative Karnataka district / pincode-prefix coordinates for IVR keypad & pincode fallback
AREA_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "560": (12.9716, 77.5946),
    "1": (12.9716, 77.5946),
    "ramanagara": (12.7209, 77.2799),
    "562": (12.7209, 77.2799),
    "2": (12.7209, 77.2799),
    "mandya": (12.5236, 76.8984),
    "571": (12.5236, 76.8984),
    "3": (12.5236, 76.8984),
    "mysuru": (12.3133, 76.6494),
    "570": (12.3133, 76.6494),
    "4": (12.3133, 76.6494),
    "tumakuru": (13.3392, 77.1140),
    "572": (13.3392, 77.1140),
    "5": (13.3392, 77.1140),
}


class MissedCallJSONPayload(BaseModel):
    From: str
    Digits: str | None = None
    district: str | None = None
    pincode: str | None = None
    latitude: float | None = None
    longitude: float | None = None


def _resolve_ivr_coords(
    digits: str | None,
    district: str | None,
    pincode: str | None,
    lat: float | None,
    lon: float | None,
) -> tuple[float, float]:
    if lat is not None and lon is not None:
        return lat, lon
    for candidate in (digits, pincode, district):
        if not candidate:
            continue
        c = candidate.strip().lower()
        if c in AREA_COORDS:
            return AREA_COORDS[c]
        if len(c) >= 3 and c[:3] in AREA_COORDS:
            return AREA_COORDS[c[:3]]
        for key, coords in AREA_COORDS.items():
            if key in c:
                return coords
    return (12.9716, 77.5946)


def _handle_missed_call_logic(
    db: Session,
    caller_phone: str,
    digits: str | None,
    district: str | None,
    pincode: str | None,
    lat: float | None,
    lon: float | None,
) -> dict:
    q_lat, q_lon = _resolve_ivr_coords(digits, district, pincode, lat, lon)
    top3 = rank_nearby_hospitals(db, latitude=q_lat, longitude=q_lon, radius_km=150.0, limit=3)

    if top3:
        lines = [
            f"{i + 1}. {h.name} ({h.distance_km:.1f}km, {h.antivenom_status.upper()}) Tel:{h.phone_emergency}"
            for i, h in enumerate(top3)
        ]
        sms_text = "SNAKESENSE TOP HOSPITALS (Call 108 now): " + " | ".join(lines)
    else:
        sms_text = "SNAKESENSE: Call 108 Ambulance immediately and proceed to the nearest district hospital."

    sms_res = get_sms_provider().send_sms(caller_phone, sms_text)
    record_dpdp_audit(
        db,
        action="ivr_missed_call_sms_reply",
        resource_type="ivr_webhook",
        resource_id=caller_phone[-4:] if len(caller_phone) >= 4 else "anon",
        details={"delivered": sms_res.delivered, "provider": sms_res.provider, "hospital_count": len(top3)},
    )
    db.commit()
    return {
        "status": "sms_sent" if sms_res.delivered else "sms_failed",
        "provider": sms_res.provider,
        "sms_body": sms_text,
        "hospitals_returned": [
            {
                "name": h.name,
                "distance_km": h.distance_km,
                "antivenom_status": h.antivenom_status,
                "phone_emergency": h.phone_emergency,
            }
            for h in top3
        ],
    }


@router.post("/missed-call", response_model=None)
def twilio_missed_call_webhook(
    From: str = Form(...),
    Digits: str | None = Form(default=None),
    district: str | None = Form(default=None),
    pincode: str | None = Form(default=None),
    twiml: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict | Response:
    """Twilio-compatible form webhook accepting missed call / keypad input and replying by SMS (or TwiML when ?twiml=true)."""
    result = _handle_missed_call_logic(db, From, Digits, district, pincode, None, None)
    if twiml:
        xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(result["sms_body"])}</Message></Response>'
        return Response(content=xml, media_type="application/xml")
    return result


@router.post("/missed-call-json")
def missed_call_json_webhook(
    payload: MissedCallJSONPayload,
    db: Session = Depends(get_db),
) -> dict:
    """JSON variant for testing/simulation of missed-call & IVR pincode/district fallback."""
    return _handle_missed_call_logic(
        db,
        payload.From,
        payload.Digits,
        payload.district,
        payload.pincode,
        payload.latitude,
        payload.longitude,
    )
