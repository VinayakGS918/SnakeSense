from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def test_demand_forecast_reorder_and_expiry_redistribution(client: TestClient, db_session: Session):
    now = datetime.now(UTC)
    today = date.today()

    donor_hosp = Hospital(
        name="Mandya Institute of Medical Sciences (MIMS)",
        district="Mandya",
        state="Karnataka",
        address="Mandya",
        latitude=12.5236,
        longitude=76.8984,
        location=(12.5236, 76.8984),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="08232221000",
        phone_emergency="108",
    )
    deficit_hosp = Hospital(
        name="Kanakapura Taluk General Hospital",
        district="Ramanagara",
        state="Karnataka",
        address="Kanakapura",
        latitude=12.5462,
        longitude=77.4199,
        location=(12.5462, 77.4199),
        services=["emergency"],
        is_24x7=True,
        phone_primary="08027522200",
        phone_emergency="108",
    )
    db_session.add_all([donor_hosp, deficit_hosp])
    db_session.flush()

    # Donor has 60 valid vials including 15 expiring in 15 days
    db_session.add_all(
        [
            AntivenomStock(
                hospital_id=donor_hosp.id,
                product="Polyvalent ASV",
                batch_no="MIMS-EXP-SOON",
                expiry_date=today + timedelta(days=15),
                quantity=15,
                verified_at=now,
            ),
            AntivenomStock(
                hospital_id=donor_hosp.id,
                product="Polyvalent ASV",
                batch_no="MIMS-LONG",
                expiry_date=today + timedelta(days=200),
                quantity=45,
                verified_at=now,
            ),
        ]
    )

    admin = User(
        email="forecast.admin@example.org",
        full_name="Forecast Admin",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.ADMIN,
    )
    citizen = User(
        email="forecast.cit@example.org",
        full_name="Citizen",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.CITIZEN,
    )
    db_session.add_all([admin, citizen])
    db_session.commit()

    # Citizen cannot access admin forecast endpoint
    cit_tok = create_access_token(str(citizen.id), citizen.role.value)
    assert client.get("/api/v1/forecasts/hospitals", headers={"Authorization": f"Bearer {cit_tok}"}).status_code == 403

    adm_tok = create_access_token(str(admin.id), admin.role.value)
    plan_resp = client.get("/api/v1/forecasts/hospitals", headers={"Authorization": f"Bearer {adm_tok}"})
    assert plan_resp.status_code == 200
    body = plan_resp.json()
    assert body["is_synthetic"] is True
    assert "human review" in body["planning_disclaimer"].lower()
    assert len(body["hospital_plans"]) == 2
    assert len(body["redistribution_suggestions"]) >= 1
    assert body["redistribution_suggestions"][0]["requires_human_approval"] is True

    metrics_resp = client.get("/api/v1/forecasts/metrics", headers={"Authorization": f"Bearer {adm_tok}"})
    assert metrics_resp.status_code == 200
    m = metrics_resp.json()
    assert len(m["models"]) == 3
    for model_info in m["models"].values():
        assert "wape" in model_info
        assert "mape" in model_info
