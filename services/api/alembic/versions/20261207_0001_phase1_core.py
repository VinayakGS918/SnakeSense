"""Phase 1 core platform tables

Revision ID: 20261207_0001
Revises:
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.models.types import GeoPoint

revision: str = "20261207_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "hospitals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("district", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("location", GeoPoint(), nullable=False),
        sa.Column("services", sa.JSON(), nullable=False),
        sa.Column("is_24x7", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("phone_primary", sa.String(length=32), nullable=False),
        sa.Column("phone_emergency", sa.String(length=32), nullable=False),
        sa.Column("sms_alert_number", sa.String(length=32), nullable=True),
        sa.Column("last_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_hospitals_name", "hospitals", ["name"])
    op.create_index("ix_hospitals_district", "hospitals", ["district"])
    if is_pg:
        op.execute("CREATE INDEX ix_hospitals_location_gist ON hospitals USING GIST (location)")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("citizen", "hospital_staff", "admin", name="user_role"),
            nullable=False,
        ),
        sa.Column(
            "hospital_id",
            sa.Uuid(),
            sa.ForeignKey("hospitals.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("preferred_language", sa.String(length=8), nullable=False, server_default="en"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_phone", "users", ["phone"])
    op.create_index("ix_users_hospital_id", "users", ["hospital_id"])

    op.create_table(
        "antivenom_stock",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "hospital_id",
            sa.Uuid(),
            sa.ForeignKey("hospitals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("product", sa.String(length=200), nullable=False),
        sa.Column("batch_no", sa.String(length=100), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "verified_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_antivenom_stock_hospital_id", "antivenom_stock", ["hospital_id"])
    op.create_index("ix_antivenom_stock_expiry_date", "antivenom_stock", ["expiry_date"])
    op.create_index("ix_antivenom_stock_verified_at", "antivenom_stock", ["verified_at"])

    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("reference_code", sa.String(length=32), nullable=False),
        sa.Column(
            "reported_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_hospital_id",
            sa.Uuid(),
            sa.ForeignKey("hospitals.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("location", GeoPoint(), nullable=False),
        sa.Column("location_source", sa.String(length=32), nullable=False),
        sa.Column("location_label", sa.String(length=255), nullable=True),
        sa.Column("victim_age_band", sa.String(length=24), nullable=False),
        sa.Column("symptoms", sa.JSON(), nullable=False),
        sa.Column("bite_time_minutes_ago", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("callback_phone", sa.String(length=32), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "reported",
                "hospital_notified",
                "en_route",
                "arrived",
                "admitted",
                "resolved",
                "cancelled",
                name="incident_status",
            ),
            nullable=False,
        ),
        sa.Column("pre_alert_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sms_fallback_payload", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_incidents_reference_code", "incidents", ["reference_code"], unique=True)
    op.create_index("ix_incidents_reported_by_user_id", "incidents", ["reported_by_user_id"])
    op.create_index("ix_incidents_assigned_hospital_id", "incidents", ["assigned_hospital_id"])
    op.create_index("ix_incidents_reported_at", "incidents", ["reported_at"])
    op.create_index("ix_incidents_status", "incidents", ["status"])
    if is_pg:
        op.execute("CREATE INDEX ix_incidents_location_gist ON incidents USING GIST (location)")

    op.create_table(
        "incident_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("old_status", sa.String(length=32), nullable=True),
        sa.Column("new_status", sa.String(length=32), nullable=True),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_incident_events_incident_id", "incident_events", ["incident_id"])


def downgrade() -> None:
    op.drop_table("incident_events")
    op.drop_table("incidents")
    op.drop_table("antivenom_stock")
    op.drop_table("users")
    op.drop_table("hospitals")
