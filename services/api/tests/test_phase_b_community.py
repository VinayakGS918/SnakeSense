"""Phase B tests: verified rescuer directory, admin approval gates, and DPDP opt-in/opt-out seasonal alerts."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.user import User, UserRole


def _make_user(db: Session, email: str, role: UserRole) -> dict[str, str]:
    user = User(
        email=email,
        full_name=email.split("@")[0],
        hashed_password=hash_password("TestPass!2026"),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"Authorization": f"Bearer {create_access_token(str(user.id), user.role.value)}"}


def test_rescuer_directory_verification_workflow_and_hospital_first_notice(client: TestClient, db_session: Session) -> None:
    citizen_hdrs = _make_user(db_session, "cit_b@test.org", UserRole.CITIZEN)
    admin_hdrs = _make_user(db_session, "admin_b@test.org", UserRole.ADMIN)

    # Citizen nomination cannot self-verify even if verify_immediately=True is passed
    nom = client.post(
        "/api/v1/community/rescuers",
        json={
            "full_name": "Volunteer Pending One",
            "district": "Mandya",
            "state": "Karnataka",
            "phone": "+919988776655",
            "verify_immediately": True,
        },
        headers=citizen_hdrs,
    )
    assert nom.status_code == 201
    rescuer_id = nom.json()["id"]
    assert nom.json()["is_verified"] is False

    # Public listing excludes unverified rescuers and shows mandatory victim-first notice
    pub_before = client.get("/api/v1/community/rescuers?district=Mandya")
    assert pub_before.status_code == 200
    assert "hospital" in pub_before.json()["hospital_first_notice"].lower()
    assert all(r["id"] != rescuer_id for r in pub_before.json()["rescuers"])

    # Citizen forbidden from verifying
    forb = client.patch(
        f"/api/v1/community/rescuers/{rescuer_id}/verify",
        json={"is_verified": True},
        headers=citizen_hdrs,
    )
    assert forb.status_code == 403

    # Admin verifies rescuer -> appears publicly by district
    appr = client.patch(
        f"/api/v1/community/rescuers/{rescuer_id}/verify",
        json={"is_verified": True},
        headers=admin_hdrs,
    )
    assert appr.status_code == 200
    assert appr.json()["is_verified"] is True

    pub_after = client.get("/api/v1/community/rescuers?district=Mandya")
    assert pub_after.status_code == 200
    assert any(r["id"] == rescuer_id for r in pub_after.json()["rescuers"])


def test_seasonal_alerts_dpdp_opt_in_and_opt_out(client: TestClient, db_session: Session) -> None:
    admin_hdrs = _make_user(db_session, "admin_alerts@test.org", UserRole.ADMIN)
    citizen_hdrs = _make_user(db_session, "cit_alerts@test.org", UserRole.CITIZEN)

    # Must require explicit DPDP consent_given=True
    r_no_consent = client.post(
        "/api/v1/community/alerts/subscribe",
        json={"phone": "+919111222333", "district": "Ramanagara", "consent_given": False},
    )
    assert r_no_consent.status_code == 400

    # Valid opt-in
    r_ok = client.post(
        "/api/v1/community/alerts/subscribe",
        json={
            "phone": "+919111222333",
            "district": "Ramanagara",
            "cell_id": "KA-RMG-01",
            "preferred_language": "kn",
            "consent_given": True,
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "subscribed"

    # Non-admin blocked from triggering blast
    r_cit_blast = client.post(
        "/api/v1/community/alerts/send",
        json={"district": "Ramanagara", "message": "Pre-monsoon warning: use torch & raised bed nets."},
        headers=citizen_hdrs,
    )
    assert r_cit_blast.status_code == 403

    # Admin blast matches subscriber
    r_blast1 = client.post(
        "/api/v1/community/alerts/send",
        json={"district": "Ramanagara", "message": "Pre-monsoon warning: use torch & raised bed nets."},
        headers=admin_hdrs,
    )
    assert r_blast1.status_code == 200
    assert r_blast1.json()["matched_subscribers"] == 1
    assert r_blast1.json()["delivered"] == 1

    # Opt-out excludes subscriber from subsequent blasts
    r_unsub = client.post("/api/v1/community/alerts/unsubscribe", json={"phone": "+919111222333"})
    assert r_unsub.status_code == 200

    r_blast2 = client.post(
        "/api/v1/community/alerts/send",
        json={"district": "Ramanagara", "message": "Second monsoon reminder: call 108 if bitten."},
        headers=admin_hdrs,
    )
    assert r_blast2.status_code == 200
    assert r_blast2.json()["matched_subscribers"] == 0
