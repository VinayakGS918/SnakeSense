"""Phase C tests: 24h stock verification loop, onboarding approval, anonymized case outcomes, and CSV/PDF reports."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def _user(db: Session, email: str, role: UserRole, hospital_id=None) -> tuple[User, dict[str, str]]:
    u = User(
        email=email,
        full_name=email.split("@")[0],
        hashed_password=hash_password("TestPass!2026"),
        role=role,
        hospital_id=hospital_id,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    extra = {"hospital_id": str(u.hospital_id)} if u.hospital_id else None
    return u, {"Authorization": f"Bearer {create_access_token(str(u.id), u.role.value, extra)}"}


def test_stock_verification_loop_and_signed_link_confirmation(client: TestClient, db_session: Session) -> None:
    stale_hosp = Hospital(
        name="Stale Prompt Target Hosp",
        district="Tumakuru",
        state="Karnataka",
        address="NH 48",
        latitude=13.3392,
        longitude=77.1140,
        location=(13.3392, 77.1140),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918162200100",
        phone_emergency="108",
        last_confirmed_at=datetime.now(UTC) - timedelta(hours=36),
        approval_status="approved",
    )
    db_session.add(stale_hosp)
    db_session.commit()

    _, admin_hdrs = _user(db_session, "admin_loop@test.org", UserRole.ADMIN)

    prompt_resp = client.post("/api/v1/admin/stock/send-verification-prompts", headers=admin_hdrs)
    assert prompt_resp.status_code == 200
    body = prompt_resp.json()
    assert body["prompts_sent"] == 1
    token = body["targets"][0]["confirm_token"]

    # Confirm via SMS-style link token
    conf_resp = client.post(f"/api/v1/admin/stock/confirm-link?token={token}")
    assert conf_resp.status_code == 200
    assert conf_resp.json()["status"] == "stock_confirmed"

    acc_resp = client.get("/api/v1/admin/hospitals/accountability", headers=admin_hdrs)
    assert acc_resp.status_code == 200
    row = next(r for r in acc_resp.json()["hospitals"] if r["id"] == str(stale_hosp.id))
    assert row["is_stale_over_24h"] is False
    assert row["verification_prompts_sent"] == 1
    assert row["verification_confirmations"] >= 1


def test_hospital_onboarding_approval_and_demo_hiding(client: TestClient, db_session: Session) -> None:
    _, staff_hdrs = _user(db_session, "onboard_staff@test.org", UserRole.HOSPITAL_STAFF)
    _, admin_hdrs = _user(db_session, "onboard_admin@test.org", UserRole.ADMIN)

    onb = client.post(
        "/api/v1/hospitals/onboard",
        json={
            "name": "Staff Self-Registered Clinic",
            "district": "Mandya",
            "state": "Karnataka",
            "address": "Main Bazar",
            "latitude": 12.5236,
            "longitude": 76.8984,
            "services": ["emergency"],
            "is_24x7": True,
            "phone_primary": "+918232111222",
            "phone_emergency": "+918232111222",
        },
        headers=staff_hdrs,
    )
    assert onb.status_code == 201
    hosp_id = onb.json()["id"]
    assert onb.json()["approval_status"] == "pending"

    # Hidden from public list until approved
    pub_list = client.get("/api/v1/hospitals").json()
    assert all(h["id"] != hosp_id for h in pub_list)

    # Admin approves -> visible publicly
    appr = client.patch(
        f"/api/v1/hospitals/{hosp_id}/approve",
        json={"approval_status": "approved", "is_demo_record": False},
        headers=admin_hdrs,
    )
    assert appr.status_code == 200
    assert any(h["id"] == hosp_id for h in client.get("/api/v1/hospitals").json())

    # Admin marks as demo -> excluded from public list again
    demo_hide = client.patch(
        f"/api/v1/hospitals/{hosp_id}/approve",
        json={"approval_status": "approved", "is_demo_record": True},
        headers=admin_hdrs,
    )
    assert demo_hide.status_code == 200
    assert all(h["id"] != hosp_id for h in client.get("/api/v1/hospitals").json())


def test_case_outcome_pipeline_and_gov_csv_pdf_reports(client: TestClient, db_session: Session) -> None:
    hosp = Hospital(
        name="Outcome Tracking Hosp",
        district="Ramanagara",
        state="Karnataka",
        address="BM Rd",
        latitude=12.7209,
        longitude=77.2799,
        location=(12.7209, 77.2799),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918027271100",
        phone_emergency="108",
        last_confirmed_at=datetime.now(UTC),
        approval_status="approved",
    )
    db_session.add(hosp)
    db_session.commit()

    _, staff_hdrs = _user(db_session, "staff_out@test.org", UserRole.HOSPITAL_STAFF, hospital_id=hosp.id)
    _, admin_hdrs = _user(db_session, "admin_rep@test.org", UserRole.ADMIN)

    inc = client.post(
        "/api/v1/incidents",
        json={
            "latitude": 12.7209,
            "longitude": 77.2799,
            "location_source": "gps",
            "victim_age_band": "18-40",
            "symptoms": ["swelling"],
            "assigned_hospital_id": str(hosp.id),
            "consent_given": True,
        },
    ).json()["incident"]

    out_resp = client.post(
        f"/api/v1/incidents/{inc['id']}/outcome",
        json={
            "arrival_delay_minutes": 42,
            "outcome": "recovered",
            "complications": ["local_swelling"],
            "asv_reaction": False,
            "vials_used": 10,
        },
        headers=staff_hdrs,
    )
    assert out_resp.status_code == 201
    assert out_resp.json()["district"] == "Ramanagara"

    # Outcomes summary, demand forecast, and risk-map include anonymized aggregate count
    summ = client.get("/api/v1/outcomes/summary", headers=admin_hdrs)
    assert summ.status_code == 200
    assert summ.json()["total_outcomes"] == 1

    fc = client.get("/api/v1/forecasts/hospitals", headers=admin_hdrs)
    assert fc.status_code == 200
    assert fc.json()["total_real_outcomes_ingested"] == 1

    rm = client.get("/api/v1/risk-map?month=7")
    assert rm.status_code == 200
    assert rm.json()["total_real_outcomes"] == 1

    # Admin-only privacy-safe CSV and PDF reports
    assert client.get("/api/v1/admin/reports/summary.csv", headers=staff_hdrs).status_code == 403

    csv_resp = client.get("/api/v1/admin/reports/summary.csv", headers=admin_hdrs)
    assert csv_resp.status_code == 200
    assert "Ramanagara" in csv_resp.text
    assert "12.7209" not in csv_resp.text  # Never exposes victim coordinates

    pdf_resp = client.get("/api/v1/admin/reports/summary.pdf", headers=admin_hdrs)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-1.4")
    assert b"Ramanagara" in pdf_resp.content
