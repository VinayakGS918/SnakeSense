from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def test_stale_stock_turns_available_after_verify_now_and_expiry_alerts(
    client: TestClient, db_session: Session
):
    now = datetime.now(UTC)
    hosp = Hospital(
        name="Mandya Care Center",
        district="Mandya",
        state="Karnataka",
        address="Hwy 275",
        latitude=12.52,
        longitude=76.90,
        location=(12.52, 76.90),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="0823210000",
        phone_emergency="108",
    )
    db_session.add(hosp)
    db_session.flush()

    staff = User(
        email="mandya.staff@example.org",
        full_name="Mandya Officer",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp.id,
    )
    db_session.add(staff)

    # Stale batch expiring in 5 days + expired batch
    stale_batch = AntivenomStock(
        hospital_id=hosp.id,
        product="Polyvalent ASV",
        batch_no="B-EXPIRING",
        expiry_date=date.today() + timedelta(days=5),
        quantity=10,
        verified_at=now - timedelta(hours=72),
    )
    expired_batch = AntivenomStock(
        hospital_id=hosp.id,
        product="Polyvalent ASV",
        batch_no="B-EXPIRED",
        expiry_date=date.today() - timedelta(days=2),
        quantity=4,
        verified_at=now - timedelta(hours=1),
    )
    db_session.add_all([stale_batch, expired_batch])
    db_session.commit()

    # Before verify-now: expiring batch is stale, expired batch doesn't count as available
    before = client.get(f"/api/v1/hospitals/{hosp.id}/stock")
    assert before.status_code == 200
    assert before.json()["antivenom_status"] == "stale"
    assert before.json()["is_stock_stale"] is True
    assert before.json()["fresh_valid_vials"] == 0
    assert len(before.json()["expiry_alerts"]) == 2
    severities = {a["batch_no"]: a["severity"] for a in before.json()["expiry_alerts"]}
    assert severities["B-EXPIRING"] == "critical_7d"
    assert severities["B-EXPIRED"] == "expired"

    # Staff hits Verify Now
    token = create_access_token(str(staff.id), staff.role.value)
    verify = client.post(
        f"/api/v1/hospitals/{hosp.id}/stock/verify-now",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert verify.status_code == 200
    after = verify.json()
    assert after["antivenom_status"] == "available"
    assert after["is_stock_stale"] is False
    assert after["fresh_valid_vials"] == 10
    assert after["last_verified_at"] is not None

    # Staff adds a new batch and updates quantity
    created = client.post(
        f"/api/v1/hospitals/{hosp.id}/stock",
        json={
            "product": "Polyvalent ASV Lyophilized",
            "batch_no": "NEW-2026",
            "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
            "quantity": 12,
            "verify_now": True,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert created.status_code == 201
    batch_id = created.json()["id"]

    patched = client.patch(
        f"/api/v1/hospitals/{hosp.id}/stock/{batch_id}",
        json={"quantity": 16, "verify_now": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert patched.status_code == 200
    assert patched.json()["quantity"] == 16
