"""Idempotent seed script for SnakeSense Phase 1 development and demo data."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.antivenom_stock import AntivenomStock
from app.models.community import VerifiedRescuer
from app.models.hospital import Hospital
from app.models.incident import Incident, IncidentEvent, IncidentStatus
from app.models.user import User, UserRole


def seed_all() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing_hosp = db.scalar(select(Hospital).limit(1))
        if existing_hosp is not None:
            print("Database already seeded; skipping.")
            return

        now = datetime.now(UTC)
        today = date.today()

        hospitals_data = [
            {
                "name": "Victoria Hospital & Snakebite Care Unit",
                "district": "Bengaluru Urban",
                "state": "Karnataka",
                "address": "Fort Road, New Tharagupet, Bengaluru 560002",
                "latitude": 12.9636,
                "longitude": 77.5736,
                "services": ["emergency", "icu", "ventilator", "antivenom_polyvalent", "dialysis"],
                "is_24x7": True,
                "phone_primary": "+918026701150",
                "phone_emergency": "108",
                "sms_alert_number": "+918026701150",
                "last_confirmed_at": now - timedelta(hours=2),
                "stock": [
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Lyophilized",
                        "ASV-2026-A1",
                        today + timedelta(days=240),
                        24,
                        now - timedelta(hours=2),
                    ),
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Liquid",
                        "ASV-2026-B4",
                        today + timedelta(days=18),
                        6,
                        now - timedelta(hours=2),
                    ),
                ],
            },
            {
                "name": "St. John's Medical College Hospital",
                "district": "Bengaluru Urban",
                "state": "Karnataka",
                "address": "Sarjapur Main Rd, Koramangala, Bengaluru 560034",
                "latitude": 12.9293,
                "longitude": 77.6209,
                "services": ["emergency", "icu", "ventilator", "antivenom_polyvalent", "ambulance"],
                "is_24x7": True,
                "phone_primary": "+918022065000",
                "phone_emergency": "+918022065108",
                "sms_alert_number": "+918022065108",
                "last_confirmed_at": now - timedelta(hours=4),
                "stock": [
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Lyophilized",
                        "SJ-ASV-88",
                        today + timedelta(days=310),
                        18,
                        now - timedelta(hours=4),
                    ),
                ],
            },
            {
                "name": "Ramanagara District Hospital",
                "district": "Ramanagara",
                "state": "Karnataka",
                "address": "BM Road, Ramanagara 562159",
                "latitude": 12.7209,
                "longitude": 77.2799,
                "services": ["emergency", "antivenom_polyvalent", "ambulance"],
                "is_24x7": True,
                "phone_primary": "+918027271100",
                "phone_emergency": "+918027271108",
                "sms_alert_number": "+918027271108",
                "last_confirmed_at": now - timedelta(hours=40),
                # Stale (>24h) stock to demonstrate stale-stock flagging
                "stock": [
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Lyophilized",
                        "RMG-441",
                        today + timedelta(days=120),
                        12,
                        now - timedelta(hours=40),
                    ),
                ],
            },
            {
                "name": "Mandya Institute of Medical Sciences (MIMS)",
                "district": "Mandya",
                "state": "Karnataka",
                "address": "Bengaluru-Mysuru Hwy, Mandya 571401",
                "latitude": 12.5236,
                "longitude": 76.8984,
                "services": ["emergency", "icu", "ventilator", "antivenom_polyvalent", "dialysis"],
                "is_24x7": True,
                "phone_primary": "+918232221000",
                "phone_emergency": "+918232221108",
                "sms_alert_number": "+918232221108",
                "last_confirmed_at": now - timedelta(hours=1),
                "stock": [
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Lyophilized",
                        "MIMS-2601",
                        today + timedelta(days=180),
                        30,
                        now - timedelta(hours=1),
                    ),
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Batch Expiring",
                        "MIMS-2509",
                        today + timedelta(days=5),
                        4,
                        now - timedelta(hours=1),
                    ),
                ],
            },
            {
                "name": "Kanakapura Taluk General Hospital",
                "district": "Ramanagara",
                "state": "Karnataka",
                "address": "NH 948, Kanakapura 562117",
                "latitude": 12.5462,
                "longitude": 77.4199,
                "services": ["emergency", "ambulance"],
                "is_24x7": True,
                "phone_primary": "+918027522200",
                "phone_emergency": "+918027522108",
                "sms_alert_number": None,
                "last_confirmed_at": None,
                # Unknown stock (0 records) — must still be returned in nearby searches
                "stock": [],
            },
            {
                "name": "K.R. Hospital (Mysuru Medical College)",
                "district": "Mysuru",
                "state": "Karnataka",
                "address": "Irwin Road, Mysuru 570001",
                "latitude": 12.3133,
                "longitude": 76.6494,
                "services": ["emergency", "icu", "ventilator", "antivenom_polyvalent", "dialysis"],
                "is_24x7": True,
                "phone_primary": "+918212420300",
                "phone_emergency": "+918212420108",
                "sms_alert_number": "+918212420108",
                "last_confirmed_at": now - timedelta(hours=3),
                "stock": [
                    (
                        "Polyvalent Anti-Snake Venom (ASV) - Lyophilized",
                        "MYS-26-10",
                        today + timedelta(days=275),
                        22,
                        now - timedelta(hours=3),
                    ),
                ],
            },
        ]

        created_hospitals: list[Hospital] = []
        for item in hospitals_data:
            hosp = Hospital(
                name=item["name"],
                district=item["district"],
                state=item["state"],
                address=item["address"],
                latitude=item["latitude"],
                longitude=item["longitude"],
                location=(item["latitude"], item["longitude"]),
                services=item["services"],
                is_24x7=item["is_24x7"],
                phone_primary=item["phone_primary"],
                phone_emergency=item["phone_emergency"],
                sms_alert_number=item["sms_alert_number"],
                last_confirmed_at=item["last_confirmed_at"],
                icu_beds_available=6 if "icu" in item["services"] else 1,
                ventilators_available=4 if "ventilator" in item["services"] else 0,
                blood_bank_ready="icu" in item["services"],
                physician_on_duty=True if item["last_confirmed_at"] else False,
                readiness_updated_at=item["last_confirmed_at"] or now,
                approval_status="approved",
                reliability_score=(
                    0.95
                    if item["last_confirmed_at"]
                    and (now - item["last_confirmed_at"]).total_seconds() < 86400
                    else 0.72
                ),
            )
            db.add(hosp)
            db.flush()
            for prod, batch_no, exp, qty, ver_at in item["stock"]:
                db.add(
                    AntivenomStock(
                        hospital_id=hosp.id,
                        product=prod,
                        batch_no=batch_no,
                        expiry_date=exp,
                        quantity=qty,
                        verified_at=ver_at,
                    )
                )
            created_hospitals.append(hosp)

        admin_user = User(
            email="admin@snakesense.org",
            phone="+919900000001",
            full_name="State Health Coordinator (Demo)",
            hashed_password=hash_password("SnakeSenseAdmin!2026"),
            role=UserRole.ADMIN,
            preferred_language="en",
        )
        staff_victoria = User(
            email="staff.victoria@snakesense.org",
            phone="+919900000002",
            full_name="Dr. Kavya Rao (Victoria Duty Officer)",
            hashed_password=hash_password("HospitalStaff!2026"),
            role=UserRole.HOSPITAL_STAFF,
            hospital_id=created_hospitals[0].id,
            preferred_language="kn",
        )
        staff_mandya = User(
            email="staff.mandya@snakesense.org",
            phone="+919900000003",
            full_name="Dr. Ramesh Gowda (MIMS Mandya)",
            hashed_password=hash_password("HospitalStaff!2026"),
            role=UserRole.HOSPITAL_STAFF,
            hospital_id=created_hospitals[3].id,
            preferred_language="kn",
        )
        citizen_user = User(
            email="citizen@snakesense.org",
            phone="+919900000004",
            full_name="Demo Citizen Responder",
            hashed_password=hash_password("CitizenDemo!2026"),
            role=UserRole.CITIZEN,
            preferred_language="en",
        )
        db.add_all([admin_user, staff_victoria, staff_mandya, citizen_user])
        db.flush()

        sample_incident = Incident(
            reference_code="SS-DEMO-0001",
            reported_by_user_id=citizen_user.id,
            assigned_hospital_id=created_hospitals[0].id,
            reported_at=now - timedelta(minutes=25),
            latitude=12.9502,
            longitude=77.5801,
            location=(12.9502, 77.5801),
            location_source="manual",
            location_label="Near Lalbagh West Gate (Synthetic Demo)",
            victim_age_band="18-40",
            symptoms=["swelling", "severe_pain"],
            bite_time_minutes_ago=35,
            notes="Synthetic demo incident for hospital portal testing.",
            status=IncidentStatus.HOSPITAL_NOTIFIED,
            pre_alert_sent_at=now - timedelta(minutes=24),
            sms_fallback_payload=(
                "SNAKEBITE ALERT SS-DEMO-0001: Loc 12.95020,77.58010; "
                "Age 18-40; Symptoms: swelling,severe_pain. Patient en route."
            ),
        )
        db.add(sample_incident)
        db.flush()
        db.add(
            IncidentEvent(
                incident_id=sample_incident.id,
                event_type="created",
                new_status=IncidentStatus.REPORTED.value,
                actor_user_id=citizen_user.id,
                details={"synthetic_demo": True},
            )
        )
        db.add(
            IncidentEvent(
                incident_id=sample_incident.id,
                event_type="pre_alert_sent",
                old_status=IncidentStatus.REPORTED.value,
                new_status=IncidentStatus.HOSPITAL_NOTIFIED.value,
                actor_user_id=citizen_user.id,
                details={"provider": "console", "synthetic_demo": True},
            )
        )

        # Seed admin-verified wildlife rescuers for Karnataka districts (Phase B)
        db.add_all(
            [
                VerifiedRescuer(
                    full_name="Arjun Hegde (BBMP Wildlife Cell)",
                    district="Bengaluru Urban",
                    state="Karnataka",
                    phone="+919845001122",
                    organization="BBMP Forest & Wildlife Rescue Volunteer",
                    authorization_id="KFD-BLR-2026-014",
                    is_verified=True,
                    verified_by=admin_user.id,
                ),
                VerifiedRescuer(
                    full_name="Manjunath Gowda",
                    district="Ramanagara",
                    state="Karnataka",
                    phone="+919845003344",
                    organization="Ramanagara District Forest Department Rescue Partner",
                    authorization_id="KFD-RMG-2026-009",
                    is_verified=True,
                    verified_by=admin_user.id,
                ),
                VerifiedRescuer(
                    full_name="Raghavendra K.",
                    district="Mandya",
                    state="Karnataka",
                    phone="+919845005566",
                    organization="Mandya Wildlife Conservation Trust",
                    authorization_id="KFD-MND-2026-021",
                    is_verified=True,
                    verified_by=admin_user.id,
                ),
                VerifiedRescuer(
                    full_name="Deepa Narasimhan",
                    district="Mysuru",
                    state="Karnataka",
                    phone="+919845007788",
                    organization="Mysuru Urban Snake Helpline",
                    authorization_id="KFD-MYS-2026-033",
                    is_verified=True,
                    verified_by=admin_user.id,
                ),
            ]
        )

        db.commit()
        print("Seeded SnakeSense Phase 1 data successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_all()
