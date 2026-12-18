import io
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def test_full_system_smoke_phases_1_to_5(client: TestClient, db_session: Session):
    """End-to-end smoke verification covering Phases 1 through 5 in one cohesive workflow."""
    now = datetime.now(UTC)
    today = date.today()

    victoria = Hospital(
        name="Victoria Hospital & Snakebite Care Unit",
        district="Bengaluru Urban",
        state="Karnataka",
        address="Fort Road, Bengaluru",
        latitude=12.9636,
        longitude=77.5736,
        location=(12.9636, 77.5736),
        services=["emergency", "icu", "ventilator", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="+918026701150",
        phone_emergency="108",
        sms_alert_number="+918026701150",
        last_confirmed_at=now - timedelta(hours=2),
    )
    ramanagara = Hospital(
        name="Ramanagara District Hospital",
        district="Ramanagara",
        state="Karnataka",
        address="BM Road, Ramanagara",
        latitude=12.7209,
        longitude=77.2799,
        location=(12.7209, 77.2799),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="+918027271100",
        phone_emergency="108",
        last_confirmed_at=now - timedelta(hours=40),
    )
    kanakapura = Hospital(
        name="Kanakapura Taluk General Hospital",
        district="Ramanagara",
        state="Karnataka",
        address="NH 948, Kanakapura",
        latitude=12.5462,
        longitude=77.4199,
        location=(12.5462, 77.4199),
        services=["emergency"],
        is_24x7=True,
        phone_primary="+918027522200",
        phone_emergency="108",
    )
    db_session.add_all([victoria, ramanagara, kanakapura])
    db_session.flush()

    db_session.add_all(
        [
            AntivenomStock(
                hospital_id=victoria.id,
                product="Polyvalent ASV",
                batch_no="VIC-26",
                expiry_date=today + timedelta(days=120),
                quantity=24,
                verified_at=now - timedelta(hours=2),
            ),
            AntivenomStock(
                hospital_id=ramanagara.id,
                product="Polyvalent ASV",
                batch_no="RMG-26",
                expiry_date=today + timedelta(days=20),
                quantity=18,
                verified_at=now - timedelta(hours=40),
            ),
        ]
    )

    admin = User(
        email="e2e.admin@snakesense.org",
        full_name="E2E Admin",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.ADMIN,
    )
    db_session.add(admin)
    db_session.commit()

    # Phase 1: Nearby hospitals, static first aid, anonymous incident report
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/guidance/first-aid?lang=hi").status_code == 200
    nearby = client.get("/api/v1/hospitals/nearby?lat=12.9716&lon=77.5946").json()
    assert nearby["total_found"] == 3
    statuses = {h["name"]: h["antivenom_status"] for h in nearby["hospitals"]}
    assert statuses[victoria.name] == "available"
    assert statuses[ramanagara.name] == "stale"
    assert statuses[kanakapura.name] == "unknown"

    inc = client.post(
        "/api/v1/incidents",
        json={
            "latitude": 12.96,
            "longitude": 77.58,
            "location_source": "manual",
            "victim_age_band": "18-40",
            "symptoms": ["swelling"],
            "send_pre_alert": True,
        },
    )
    assert inc.status_code == 201

    # Phase 2: Optional identification
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(140, 100, 60)).save(buf, format="PNG")
    buf.seek(0)
    ident = client.post("/api/v1/identify", files={"file": ("test.png", buf, "image/png")})
    assert ident.status_code == 200
    assert "Do not wait for identification" in ident.json()["safety_banner"]

    # Phase 3: Aggregated risk map
    risk = client.get("/api/v1/risk-map?month=8")
    assert risk.status_code == 200
    assert risk.json()["type"] == "FeatureCollection"

    # Phase 4: Demand forecast plan (Admin)
    adm_tok = create_access_token(str(admin.id), admin.role.value)
    fc = client.get("/api/v1/forecasts/hospitals", headers={"Authorization": f"Bearer {adm_tok}"})
    assert fc.status_code == 200
    assert len(fc.json()["hospital_plans"]) == 3

    # Phase 5: Multilingual guidance assistant (Hindi)
    qa = client.post(
        "/api/v1/assistant/query",
        json={"query": "रस्सी बांधनी चाहिए?", "lang": "hi"},
    )
    assert qa.status_code == 200
    assert qa.json()["matched"] is True
