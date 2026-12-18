from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital


def test_hospital_ranking_prefers_fresh_stock_and_never_hides_unknown(
    client: TestClient, db_session: Session
):
    now = datetime.now(UTC)
    future_date = date.today() + timedelta(days=120)

    # 1. Close hospital with UNKNOWN stock (no rows) — must still appear in results!
    hosp_unknown = Hospital(
        name="Closest Unknown Stock Clinic",
        district="Bengaluru",
        state="Karnataka",
        address="1 km away",
        latitude=12.972,
        longitude=77.595,
        location=(12.972, 77.595),
        services=["emergency"],
        is_24x7=True,
        phone_primary="0801111111",
        phone_emergency="108",
    )

    # 2. Close hospital with STALE stock (> 24h)
    hosp_stale = Hospital(
        name="Stale Stock Hospital",
        district="Bengaluru",
        state="Karnataka",
        address="2 km away",
        latitude=12.980,
        longitude=77.600,
        location=(12.980, 77.600),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="0802222222",
        phone_emergency="108",
    )

    # 3. Nearby hospital with FRESH verified stock + ICU/ventilator
    hosp_fresh = Hospital(
        name="Fresh Verified ICU Hospital",
        district="Bengaluru",
        state="Karnataka",
        address="3 km away",
        latitude=12.990,
        longitude=77.610,
        location=(12.990, 77.610),
        services=["emergency", "icu", "ventilator", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="0803333333",
        phone_emergency="108",
    )

    db_session.add_all([hosp_unknown, hosp_stale, hosp_fresh])
    db_session.flush()

    db_session.add(
        AntivenomStock(
            hospital_id=hosp_stale.id,
            product="Polyvalent ASV",
            batch_no="STALE-01",
            expiry_date=future_date,
            quantity=15,
            verified_at=now - timedelta(hours=36),
        )
    )
    db_session.add(
        AntivenomStock(
            hospital_id=hosp_fresh.id,
            product="Polyvalent ASV",
            batch_no="FRESH-01",
            expiry_date=future_date,
            quantity=20,
            verified_at=now - timedelta(hours=2),
        )
    )
    db_session.commit()

    resp = client.get(
        "/api/v1/hospitals/nearby",
        params=[
            ("lat", "12.9716"),
            ("lon", "77.5946"),
            ("symptoms", "ptosis_drooping_eyelids"),
        ],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_found"] == 3

    names_in_order = [h["name"] for h in body["hospitals"]]
    assert names_in_order[0] == "Fresh Verified ICU Hospital"
    assert "Closest Unknown Stock Clinic" in names_in_order
    assert "Stale Stock Hospital" in names_in_order

    by_name = {h["name"]: h for h in body["hospitals"]}
    assert by_name["Fresh Verified ICU Hospital"]["antivenom_status"] == "available"
    assert by_name["Fresh Verified ICU Hospital"]["is_stock_stale"] is False
    assert by_name["Fresh Verified ICU Hospital"]["available_vials"] == 20

    assert by_name["Stale Stock Hospital"]["antivenom_status"] == "stale"
    assert by_name["Stale Stock Hospital"]["is_stock_stale"] is True
    assert by_name["Stale Stock Hospital"]["available_vials"] == 0

    assert by_name["Closest Unknown Stock Clinic"]["antivenom_status"] == "unknown"
    assert by_name["Closest Unknown Stock Clinic"]["is_stock_stale"] is True
