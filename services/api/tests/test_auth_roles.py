from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.hospital import Hospital
from app.models.user import User, UserRole


def _seed_hospital(db: Session, name: str = "Test District Hospital") -> Hospital:
    hosp = Hospital(
        name=name,
        district="Bengaluru Urban",
        state="Karnataka",
        address="100 Main Road",
        latitude=12.9716,
        longitude=77.5946,
        location=(12.9716, 77.5946),
        services=["emergency", "antivenom_polyvalent"],
        is_24x7=True,
        phone_primary="+918012345678",
        phone_emergency="108",
    )
    db.add(hosp)
    db.commit()
    db.refresh(hosp)
    return hosp


def test_citizen_register_login_and_me(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "asha@example.org",
            "password": "StrongPassword123",
            "full_name": "Asha Worker",
            "preferred_language": "kn",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["role"] == "citizen"
    assert data["user"]["preferred_language"] == "kn"
    token = data["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "asha@example.org"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "asha@example.org", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_role_enforcement_on_hospital_and_stock_endpoints(client: TestClient, db_session: Session):
    hosp_a = _seed_hospital(db_session, "Hospital A")
    hosp_b = _seed_hospital(db_session, "Hospital B")

    citizen = User(
        email="cit@example.org",
        full_name="Citizen",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.CITIZEN,
    )
    staff_a = User(
        email="staffa@example.org",
        full_name="Staff A",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.HOSPITAL_STAFF,
        hospital_id=hosp_a.id,
    )
    admin = User(
        email="admin@example.org",
        full_name="Admin",
        hashed_password=hash_password("Pass12345"),
        role=UserRole.ADMIN,
    )
    db_session.add_all([citizen, staff_a, admin])
    db_session.commit()

    cit_token = create_access_token(str(citizen.id), citizen.role.value)
    staff_a_token = create_access_token(str(staff_a.id), staff_a.role.value)
    admin_token = create_access_token(str(admin.id), admin.role.value)

    # Citizen cannot create hospitals or verify stock
    r_hosp = client.post(
        "/api/v1/hospitals",
        json={
            "name": "Unauthorized Hospital",
            "district": "Mysuru",
            "address": "Addr",
            "latitude": 12.3,
            "longitude": 76.6,
            "phone_primary": "12345",
            "phone_emergency": "108",
        },
        headers={"Authorization": f"Bearer {cit_token}"},
    )
    assert r_hosp.status_code == 403

    r_verify_cit = client.post(
        f"/api/v1/hospitals/{hosp_a.id}/stock/verify-now",
        headers={"Authorization": f"Bearer {cit_token}"},
    )
    assert r_verify_cit.status_code == 403

    # Staff A cannot manage Hospital B
    r_staff_b = client.post(
        f"/api/v1/hospitals/{hosp_b.id}/stock/verify-now",
        headers={"Authorization": f"Bearer {staff_a_token}"},
    )
    assert r_staff_b.status_code == 403

    # Staff A CAN verify Hospital A
    r_staff_a = client.post(
        f"/api/v1/hospitals/{hosp_a.id}/stock/verify-now",
        headers={"Authorization": f"Bearer {staff_a_token}"},
    )
    assert r_staff_a.status_code == 200

    # Admin CAN create a hospital and verify any hospital
    r_admin_hosp = client.post(
        "/api/v1/hospitals",
        json={
            "name": "Admin Created Hospital",
            "district": "Mandya",
            "address": "Main Rd",
            "latitude": 12.5,
            "longitude": 76.9,
            "phone_primary": "0823212345",
            "phone_emergency": "108",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r_admin_hosp.status_code == 201
