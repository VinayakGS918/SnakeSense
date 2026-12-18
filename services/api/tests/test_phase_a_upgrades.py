"""Phase A integration tests: 108 dispatch, IVR webhook, readiness ranking, expiry exclusion, handover, Tamil i18n, and DPDP audit."""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def _create_user(db: Session, email: str, role: UserRole, hospital_id: str | None = None) -> tuple[User, dict[str, str]]:
    user = User(
        email=email,
        full_name=email.split("@")[0],
        hashed_password=hash_password("TestPass!2026"),
        role=role,
        hospital_id=hospital_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(
        str(user.id),
        user.role.value,
        {"hospital_id": str(user.hospital_id)} if user.hospital_id else None,
    )
    return user, {"Authorization": f"Bearer {token}"}


def test_smarter_ranking_stale_expiry_and_approval_filter(client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    today = date.today()

    # 1. Closer hospital (~1 km) with ONLY STALE stock + expired batch
    stale_close = Hospital(
        name="Close Stale Clinic",
        district="Bengaluru Urban",
        state="Karnataka",
        address="Near Center",
        latitude=12.9720,
        longitude=77.5950,
        location=(12.9720, 77.5950),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918011111111",
        phone_emergency="+918011111111",
        last_confirmed_at=now - timedelta(hours=48),
        icu_beds_available=0,
        ventilators_available=0,
        blood_bank_ready=False,
        physician_on_duty=False,
        approval_status="approved",
    )
    # 2. Slightly farther hospital (~5 km) with FRESH verified non-expired stock + ICU/physician readiness
    fresh_ready = Hospital(
        name="Verified Ready Medical Center",
        district="Bengaluru Urban",
        state="Karnataka",
        address="Koramangala",
        latitude=12.9350,
        longitude=77.6150,
        location=(12.9350, 77.6150),
        services=["emergency", "icu", "ventilator"],
        is_24x7=True,
        phone_primary="+918022222222",
        phone_emergency="+918022222222",
        last_confirmed_at=now - timedelta(hours=1),
        icu_beds_available=6,
        ventilators_available=4,
        blood_bank_ready=True,
        physician_on_duty=True,
        readiness_updated_at=now - timedelta(hours=1),
        approval_status="approved",
        reliability_score=0.98,
    )
    # 3. Unapproved pending hospital — must NOT appear in public nearby search
    pending_hosp = Hospital(
        name="Unapproved Draft Clinic",
        district="Bengaluru Urban",
        state="Karnataka",
        address="Draft Rd",
        latitude=12.9718,
        longitude=77.5948,
        location=(12.9718, 77.5948),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918033333333",
        phone_emergency="+918033333333",
        approval_status="pending",
    )
    db_session.add_all([stale_close, fresh_ready, pending_hosp])
    db_session.flush()

    db_session.add_all(
        [
            AntivenomStock(
                hospital_id=stale_close.id,
                product="ASV",
                batch_no="STALE-1",
                expiry_date=today + timedelta(days=90),
                quantity=10,
                verified_at=now - timedelta(hours=48),
            ),
            AntivenomStock(
                hospital_id=fresh_ready.id,
                product="ASV",
                batch_no="EXP-OLD",
                expiry_date=today - timedelta(days=2),
                quantity=50,  # Expired — MUST be excluded from available_vials!
                verified_at=now - timedelta(hours=1),
            ),
            AntivenomStock(
                hospital_id=fresh_ready.id,
                product="ASV",
                batch_no="FRESH-GOOD",
                expiry_date=today + timedelta(days=180),
                quantity=16,
                verified_at=now - timedelta(hours=1),
            ),
        ]
    )
    db_session.commit()

    resp = client.get("/api/v1/hospitals/nearby?lat=12.9716&lon=77.5946&radius_km=50")
    assert resp.status_code == 200
    hospitals = resp.json()["hospitals"]
    names = [h["name"] for h in hospitals]

    assert "Unapproved Draft Clinic" not in names
    assert hospitals[0]["name"] == "Verified Ready Medical Center"
    assert hospitals[0]["available_vials"] == 16  # 50 expired vials excluded
    assert hospitals[0]["icu_beds_available"] == 6
    assert "score_breakdown" in hospitals[0]
    assert hospitals[0]["score_breakdown"]["total_score"] > hospitals[1]["score_breakdown"]["total_score"]


def test_readiness_update_permissions_and_persistence(client: TestClient, db_session: Session) -> None:
    hosp = Hospital(
        name="District Readiness Hosp",
        district="Mandya",
        state="Karnataka",
        address="Main Rd",
        latitude=12.5236,
        longitude=76.8984,
        location=(12.5236, 76.8984),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918232000001",
        phone_emergency="+918232000001",
        approval_status="approved",
    )
    db_session.add(hosp)
    db_session.commit()

    _, citizen_hdrs = _create_user(db_session, "cit_readiness@test.org", UserRole.CITIZEN)
    _, staff_hdrs = _create_user(db_session, "staff_readiness@test.org", UserRole.HOSPITAL_STAFF, hospital_id=hosp.id)

    payload = {
        "icu_beds_available": 5,
        "ventilators_available": 3,
        "blood_bank_ready": True,
        "physician_on_duty": True,
    }
    r_forbidden = client.patch(f"/api/v1/hospitals/{hosp.id}/readiness", json=payload, headers=citizen_hdrs)
    assert r_forbidden.status_code == 403

    r_ok = client.patch(f"/api/v1/hospitals/{hosp.id}/readiness", json=payload, headers=staff_hdrs)
    assert r_ok.status_code == 200
    data = r_ok.json()
    assert data["icu_beds_available"] == 5
    assert data["ventilators_available"] == 3
    assert data["blood_bank_ready"] is True
    assert data["physician_on_duty"] is True


def test_incident_severity_handover_108_dispatch_and_dpdp_withdrawal(client: TestClient, db_session: Session) -> None:
    now = datetime.now(UTC)
    hosp = Hospital(
        name="Victoria Emergency Test",
        district="Bengaluru Urban",
        state="Karnataka",
        address="Fort Rd",
        latitude=12.9636,
        longitude=77.5736,
        location=(12.9636, 77.5736),
        services=["emergency", "icu"],
        is_24x7=True,
        phone_primary="+918026701150",
        phone_emergency="108",
        sms_alert_number="+918026701150",
        last_confirmed_at=now - timedelta(hours=1),
        icu_beds_available=4,
        ventilators_available=2,
        physician_on_duty=True,
        approval_status="approved",
    )
    db_session.add(hosp)
    db_session.commit()

    create_resp = client.post(
        "/api/v1/incidents",
        json={
            "latitude": 12.9716,
            "longitude": 77.5946,
            "location_source": "gps",
            "victim_age_band": "18-40",
            "reported_by_role": "asha_worker",
            "symptoms": ["ptosis_drooping_eyelids", "bleeding"],
            "symptom_timeline": [
                {"symptom": "ptosis_drooping_eyelids", "recorded_at": "2026-12-14T10:00:00Z"},
                {"symptom": "bleeding", "recorded_at": "2026-12-14T10:05:00Z"},
            ],
            "bite_time_minutes_ago": 25,
            "callback_phone": "+919845012345",
            "consent_given": True,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    inc_id = created["incident"]["id"]
    rep_token = created["reporter_token"]
    flags = created["incident"]["severity_flags"]
    assert "neurological_signs_reported" in flags
    assert "bleeding_signs_reported" in flags
    assert created["incident"]["reported_by_role"] == "asha_worker"

    # Dispatch 108 behind pluggable mock adapter
    disp_resp = client.post(
        f"/api/v1/incidents/{inc_id}/dispatch-108",
        headers={"X-Reporter-Token": rep_token},
    )
    assert disp_resp.status_code == 200
    disp = disp_resp.json()
    assert disp["adapter_name"] == "mock_108"
    assert disp["status"] == "dispatched"

    # Pre-Arrival Handover Card (must NOT prescribe antivenom)
    handover_resp = client.get(
        f"/api/v1/incidents/{inc_id}/handover",
        headers={"X-Reporter-Token": rep_token},
    )
    assert handover_resp.status_code == 200
    card = handover_resp.json()
    assert len(card["chronological_symptoms"]) == 2
    assert "does not prescribe antivenom" in card["disclaimer"].lower()

    # DPDP Consent Withdrawal redacts callback phone
    withdraw_resp = client.post(
        f"/api/v1/dpdp/incidents/{inc_id}/withdraw-consent",
        headers={"X-Reporter-Token": rep_token},
    )
    assert withdraw_resp.status_code == 200
    assert withdraw_resp.json()["status"] == "anonymized"
    assert withdraw_resp.json()["consent_given"] is False

    inc_after = client.get(f"/api/v1/incidents/{inc_id}", headers={"X-Reporter-Token": rep_token})
    assert inc_after.status_code == 200
    assert inc_after.json()["callback_phone"] is None
    assert inc_after.json()["consent_given"] is False


def test_ivr_missed_call_webhook_and_tamil_localization(client: TestClient, db_session: Session) -> None:
    hosp = Hospital(
        name="Ramanagara Civic Hosp",
        district="Ramanagara",
        state="Karnataka",
        address="BM Rd",
        latitude=12.7209,
        longitude=77.2799,
        location=(12.7209, 77.2799),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918027271100",
        phone_emergency="+918027271108",
        approval_status="approved",
    )
    db_session.add(hosp)
    db_session.commit()

    ivr_json = client.post(
        "/api/v1/webhooks/ivr/missed-call-json",
        json={"From": "+919900112233", "district": "Ramanagara", "Digits": "2"},
    )
    assert ivr_json.status_code == 200
    assert "Ramanagara Civic Hosp" in ivr_json.json()["sms_body"]

    ivr_twiml = client.post(
        "/api/v1/webhooks/ivr/missed-call",
        data={"From": "+919900112233", "district": "Ramanagara", "Digits": "2"},
    )
    assert ivr_twiml.status_code == 200
    assert ivr_twiml.json()["status"] == "sms_sent"
    assert "Ramanagara Civic Hosp" in ivr_twiml.json()["sms_body"]

    ivr_xml = client.post(
        "/api/v1/webhooks/ivr/missed-call?twiml=true",
        data={"From": "+919900112233", "district": "Ramanagara", "Digits": "2"},
    )
    assert ivr_xml.status_code == 200
    assert "<Response><Message>" in ivr_xml.text
    assert "Ramanagara Civic Hosp" in ivr_xml.text

    # Tamil guidance, assistant & optional identification
    g_ta = client.get("/api/v1/guidance/first-aid?lang=ta")
    assert g_ta.status_code == 200
    assert len(g_ta.json()["dos"]) >= 1

    a_ta = client.post("/api/v1/assistant/query", json={"query": "மருந்தளவு எவ்வளவு", "lang": "ta"})
    assert a_ta.status_code == 200
    assert a_ta.json()["is_uncertain"] is True
