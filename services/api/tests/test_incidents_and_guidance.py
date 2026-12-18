from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def test_anonymous_incident_creation_privacy_and_status_flow(
    client: TestClient, db_session: Session
):
    hosp = Hospital(
        name="Emergency Base Hospital",
        district="Bengaluru",
        state="Karnataka",
        address="MG Road",
        latitude=12.975,
        longitude=77.605,
        location=(12.975, 77.605),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="0804444444",
        phone_emergency="108",
        sms_alert_number="+918044444444",
    )
    db_session.add(hosp)
    db_session.flush()

    staff = User(
        email="base.staff@example.org",
        full_name="Base Staff",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
    )
    other_citizen = User(
        email="other.cit@example.org",
        full_name="Other Citizen",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.CITIZEN,
    )
    db_session.add_all([staff, other_citizen])
    db_session.commit()

    # Citizen creates an incident WITHOUT signing in (Safety Rule 1)
    create_resp = client.post(
        "/api/v1/incidents",
        json={
            "latitude": 12.970,
            "longitude": 77.600,
            "location_source": "manual",
            "location_label": "Near Bus Stand",
            "victim_age_band": "18-40",
            "symptoms": ["swelling", "bleeding"],
            "send_pre_alert": True,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    inc_id = created["incident"]["id"]
    reporter_token = created["reporter_token"]
    assert created["pre_alert_delivered"] is True
    assert created["incident"]["status"] == "hospital_notified"
    assert "SNAKEBITE ALERT" in created["sms_fallback_payload"]

    # Unrelated user / unauthenticated request without reporter token CANNOT read victim location (Safety Rule 6)
    unauth_get = client.get(f"/api/v1/incidents/{inc_id}")
    assert unauth_get.status_code == 403

    other_token = create_access_token(str(other_citizen.id), other_citizen.role.value)
    other_get = client.get(
        f"/api/v1/incidents/{inc_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_get.status_code == 403

    # Reporter with reporter token CAN read and update en_route, but CANNOT mark admitted
    rep_get = client.get(
        f"/api/v1/incidents/{inc_id}",
        headers={"X-Reporter-Token": reporter_token},
    )
    assert rep_get.status_code == 200

    en_route = client.patch(
        f"/api/v1/incidents/{inc_id}/status",
        json={"status": "en_route"},
        headers={"X-Reporter-Token": reporter_token},
    )
    assert en_route.status_code == 200
    assert en_route.json()["status"] == "en_route"

    forbidden_admit = client.patch(
        f"/api/v1/incidents/{inc_id}/status",
        json={"status": "admitted"},
        headers={"X-Reporter-Token": reporter_token},
    )
    assert forbidden_admit.status_code == 403

    # Assigned hospital staff sees incoming incident and marks arrived
    staff_token = create_access_token(str(staff.id), staff.role.value)
    incoming = client.get(
        "/api/v1/incidents/incoming",
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert incoming.status_code == 200
    assert len(incoming.json()) == 1

    arrived = client.patch(
        f"/api/v1/incidents/{inc_id}/status",
        json={"status": "arrived", "notes": "Patient received in ER"},
        headers={"Authorization": f"Bearer {staff_token}"},
    )
    assert arrived.status_code == 200
    assert arrived.json()["status"] == "arrived"
    assert len(arrived.json()["events"]) >= 4


def test_first_aid_guidance_static_multilingual_no_auth(client: TestClient):
    for lang in ("en", "kn", "hi"):
        resp = client.get(f"/api/v1/guidance/first-aid?lang={lang}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["language"] == lang
        assert body["clinical_review_status"] == "static_clinician_reviewed_template"
        assert len(body["dos"]) >= 4
        assert len(body["donts"]) >= 4
        assert "108" in body["emergency_helplines"]["ambulance_india"]
