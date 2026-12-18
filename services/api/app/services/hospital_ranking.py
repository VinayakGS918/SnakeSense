import math
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.schemas.hospital import AntivenomStatus, RankedHospitalRead, SuitabilityTier

SEVERE_NEURO_OR_HEMO_SYMPTOMS = {
    "ptosis_drooping_eyelids",
    "breathing_difficulty",
    "slurred_speech",
    "difficulty_swallowing",
    "bleeding",
    "unconscious",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometers."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _try_osrm_route(
    origin_lat: float, origin_lon: float, dest_lat: float, dest_lon: float, osrm_base_url: str
) -> tuple[float, int] | None:
    if not osrm_base_url:
        return None
    url = f"{osrm_base_url.rstrip('/')}/route/v1/driving/{origin_lon},{origin_lat};{dest_lon},{dest_lat}?overview=false"
    try:
        resp = httpx.get(url, timeout=1.5)
        resp.raise_for_status()
        routes = resp.json().get("routes") or []
        if not routes:
            return None
        dist_km = round(routes[0]["distance"] / 1000.0, 2)
        eta_min = max(1, round(routes[0]["duration"] / 60.0))
        return dist_km, eta_min
    except Exception:
        return None


def evaluate_hospital_stock(
    batches: list[AntivenomStock],
    now: datetime,
    freshness_hours: int,
    expiry_alert_days: int,
) -> tuple[AntivenomStatus, int, bool, datetime | None, str, bool]:
    """
    Evaluate antivenom stock status under strict safety rules:
    - Only mark 'available' if unexpired quantity > 0 AND verified within freshness threshold.
    - Flag 'stale' when verification is older than threshold (or missing).
    - Return 'unknown' when no stock records exist.
    """
    today: date = now.date()
    fresh_cutoff = now - timedelta(hours=freshness_hours)
    expiry_warn_date = today + timedelta(days=expiry_alert_days)

    if not batches:
        return (
            "unknown",
            0,
            True,
            None,
            "Stock unknown — no inventory data reported; call ahead",
            False,
        )

    verified_timestamps = [_ensure_utc(b.verified_at) for b in batches if b.verified_at is not None]
    latest_verified = max(verified_timestamps) if verified_timestamps else None

    valid_batches = [b for b in batches if b.expiry_date >= today and b.quantity > 0]
    has_expiring_soon = any(today <= b.expiry_date <= expiry_warn_date for b in valid_batches)

    fresh_valid_batches = [
        b
        for b in valid_batches
        if (v := _ensure_utc(b.verified_at)) is not None and v >= fresh_cutoff
    ]

    if fresh_valid_batches:
        total_fresh_vials = sum(b.quantity for b in fresh_valid_batches)
        newest_fresh = max(_ensure_utc(b.verified_at) for b in fresh_valid_batches if b.verified_at)  # type: ignore[arg-type]
        hours_ago = max(0, int((now - newest_fresh).total_seconds() // 3600))
        label = (
            f"Verified {hours_ago}h ago ({total_fresh_vials} vials)"
            if hours_ago > 0
            else f"Verified <1h ago ({total_fresh_vials} vials)"
        )
        return ("available", total_fresh_vials, False, newest_fresh, label, has_expiring_soon)

    if valid_batches:
        stale_vials = sum(b.quantity for b in valid_batches)
        if latest_verified:
            hours_ago = int((now - latest_verified).total_seconds() // 3600)
            label = f"Stale stock ({stale_vials} vials last verified {hours_ago}h ago — >{freshness_hours}h)"
        else:
            label = f"Stale stock ({stale_vials} vials unverified)"
        return ("stale", 0, True, latest_verified, label, has_expiring_soon)

    # All batches have quantity == 0 or are expired
    fresh_zero = any(
        (v := _ensure_utc(b.verified_at)) is not None and v >= fresh_cutoff for b in batches
    )
    if fresh_zero:
        return (
            "out_of_stock",
            0,
            False,
            latest_verified,
            "Verified recently: 0 unexpired vials in stock",
            False,
        )
    return (
        "stale",
        0,
        True,
        latest_verified,
        "Stock status stale (last check expired or > threshold) — call ahead",
        False,
    )


def rank_nearby_hospitals(
    db: Session,
    latitude: float,
    longitude: float,
    radius_km: float | None = None,
    symptoms: list[str] | None = None,
    limit: int = 20,
    now: datetime | None = None,
) -> list[RankedHospitalRead]:
    """
    Rank nearby active hospitals by distance and clinical suitability.
    Never hides hospitals with unknown or stale stock.
    """
    settings = get_settings()
    current_time = now or datetime.now(UTC)
    effective_radius = radius_km if radius_km is not None else settings.DEFAULT_SEARCH_RADIUS_KM
    freshness_hours = settings.STOCK_FRESHNESS_HOURS
    expiry_alert_days = settings.EXPIRY_ALERT_DAYS
    symptom_set = {s.lower().strip() for s in (symptoms or [])}
    needs_critical_care = bool(symptom_set & SEVERE_NEURO_OR_HEMO_SYMPTOMS)

    stmt = (
        select(Hospital)
        .where(
            Hospital.is_active.is_(True),
            Hospital.approval_status == "approved",
        )
        .options(selectinload(Hospital.stock_batches))
    )
    hospitals = list(db.scalars(stmt).all())

    candidates: list[tuple[Hospital, float]] = []
    for hosp in hospitals:
        dist = haversine_km(latitude, longitude, hosp.latitude, hosp.longitude)
        if dist <= effective_radius:
            candidates.append((hosp, dist))

    # Emergency safety fallback: if no hospitals fall inside radius, still return closest hospitals!
    if not candidates and hospitals:
        candidates = [
            (hosp, haversine_km(latitude, longitude, hosp.latitude, hosp.longitude))
            for hosp in hospitals
        ]

    ranked: list[RankedHospitalRead] = []
    for hosp, straight_km in candidates:
        osrm_res = (
            _try_osrm_route(
                latitude, longitude, hosp.latitude, hosp.longitude, settings.OSRM_BASE_URL
            )
            if len(candidates) <= 10 and settings.OSRM_BASE_URL
            else None
        )
        if osrm_res:
            distance_km, eta_minutes = osrm_res
            routing_source = "osrm"
        else:
            # Road factor ~1.25x straight-line distance at ~40 km/h average ambulance/car speed
            distance_km = round(straight_km, 2)
            road_km = straight_km * 1.25
            eta_minutes = max(2, round((road_km / 40.0) * 60.0))
            routing_source = "haversine_estimate"

        (
            antivenom_status,
            available_vials,
            is_stock_stale,
            stock_verified_at,
            freshness_label,
            has_expiring_soon,
        ) = evaluate_hospital_stock(
            hosp.stock_batches, current_time, freshness_hours, expiry_alert_days
        )

        reasons: list[str] = [f"{distance_km:.1f} km away (~{eta_minutes} min)"]
        distance_score = round(100.0 - (eta_minutes * 1.15), 2)
        stock_score = 0.0
        readiness_score = 0.0

        # Verified fresh stock gets strong advantage so a nearby stale hospital does not outrank a verified one slightly farther away
        if antivenom_status == "available":
            stock_score = round(75.0 + min(available_vials, 20) * 0.5, 2)
            reasons.append(freshness_label)
        elif antivenom_status == "stale":
            stock_score = 10.0
            reasons.append(freshness_label)
        elif antivenom_status == "unknown":
            stock_score = 5.0
            reasons.append("Stock unknown — call hospital ahead")
        else:  # out_of_stock
            stock_score = -35.0
            reasons.append("Currently 0 valid vials — call for stabilization/referral")

        if hosp.is_24x7:
            readiness_score += 12.0
            reasons.append("24x7 Emergency")
        else:
            reasons.append("Limited hours — verify open status")

        if hosp.physician_on_duty:
            readiness_score += 8.0
            reasons.append("Physician on duty")
        else:
            readiness_score -= 6.0
            reasons.append("No physician confirmed on duty")

        if hosp.icu_beds_available > 0:
            readiness_score += min(10.0, 4.0 + hosp.icu_beds_available * 1.5)
            reasons.append(f"ICU beds ready: {hosp.icu_beds_available}")
        if hosp.ventilators_available > 0:
            readiness_score += min(10.0, 4.0 + hosp.ventilators_available * 1.5)
            reasons.append(f"Ventilators ready: {hosp.ventilators_available}")
        if hosp.blood_bank_ready:
            readiness_score += 5.0
            reasons.append("Blood bank ready")

        services_lower = {s.lower() for s in (hosp.services or [])}
        if needs_critical_care:
            if (
                hosp.ventilators_available > 0
                or hosp.icu_beds_available > 0
                or "ventilator" in services_lower
                or "icu" in services_lower
            ):
                readiness_score += 15.0
                reasons.append("ICU/Ventilator readiness matched for severe symptoms")
            else:
                readiness_score -= 8.0

        score = round(distance_score + stock_score + readiness_score, 2)
        score_breakdown = {
            "distance_travel_score": round(distance_score, 2),
            "stock_freshness_score": round(stock_score, 2),
            "readiness_score": round(readiness_score, 2),
            "total_score": score,
        }

        if antivenom_status == "available" and hosp.is_24x7:
            tier: SuitabilityTier = "recommended"
        elif antivenom_status in ("available", "stale"):
            tier = "suitable_verify_stock"
        elif antivenom_status == "unknown":
            tier = "call_ahead"
        else:
            tier = "limited"

        ranked.append(
            RankedHospitalRead(
                id=hosp.id,
                name=hosp.name,
                district=hosp.district,
                state=hosp.state,
                address=hosp.address,
                latitude=hosp.latitude,
                longitude=hosp.longitude,
                services=hosp.services or [],
                is_24x7=hosp.is_24x7,
                phone_primary=hosp.phone_primary,
                phone_emergency=hosp.phone_emergency,
                last_confirmed_at=hosp.last_confirmed_at,
                icu_beds_available=hosp.icu_beds_available,
                ventilators_available=hosp.ventilators_available,
                blood_bank_ready=hosp.blood_bank_ready,
                physician_on_duty=hosp.physician_on_duty,
                readiness_updated_at=hosp.readiness_updated_at,
                distance_km=distance_km,
                eta_minutes=eta_minutes,
                routing_source=routing_source,
                antivenom_status=antivenom_status,
                available_vials=available_vials,
                is_stock_stale=is_stock_stale,
                stock_verified_at=stock_verified_at,
                stock_freshness_hours_threshold=freshness_hours,
                stock_freshness_label=freshness_label,
                has_expiring_soon_batches=has_expiring_soon,
                suitability_score=score,
                score_breakdown=score_breakdown,
                suitability_tier=tier,
                ranking_reasons=reasons,
            )
        )

    ranked.sort(key=lambda h: (-h.suitability_score, h.distance_km))
    return ranked[:limit]
