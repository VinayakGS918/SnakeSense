"""Phase A upgrade: readiness, dispatch_108, symptom timeline, severity flags, DPDP audit

Revision ID: 20261214_0002
Revises: 20261207_0001
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_0002"
down_revision: str | None = "20261207_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("hospitals", sa.Column("icu_beds_available", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("hospitals", sa.Column("ventilators_available", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("hospitals", sa.Column("blood_bank_ready", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("hospitals", sa.Column("physician_on_duty", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("hospitals", sa.Column("readiness_updated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("hospitals", sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="approved"))
    op.add_column("hospitals", sa.Column("is_demo_record", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("hospitals", sa.Column("verification_prompts_sent", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("hospitals", sa.Column("verification_confirmations", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("hospitals", sa.Column("reliability_score", sa.Float(), nullable=False, server_default="1.0"))

    op.add_column("incidents", sa.Column("reported_by_role", sa.String(length=32), nullable=False, server_default="citizen"))
    op.add_column("incidents", sa.Column("symptom_timeline", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("incidents", sa.Column("severity_flags", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("incidents", sa.Column("consent_given", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("incidents", sa.Column("consent_timestamp", sa.DateTime(timezone=True), nullable=True))
    op.add_column("incidents", sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "ambulance_dispatches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hospital_id", sa.Uuid(), sa.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("adapter_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("request_payload", sa.JSON(), nullable=False),
        sa.Column("response_payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ambulance_dispatches_incident_id", "ambulance_dispatches", ["incident_id"])

    op.create_table(
        "dpdp_audit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_dpdp_audit_logs_actor_user_id", "dpdp_audit_logs", ["actor_user_id"])
    op.create_index("ix_dpdp_audit_logs_action", "dpdp_audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("dpdp_audit_logs")
    op.drop_table("ambulance_dispatches")

    for col in (
        "retention_expires_at",
        "consent_timestamp",
        "consent_given",
        "severity_flags",
        "symptom_timeline",
        "reported_by_role",
    ):
        op.drop_column("incidents", col)

    for col in (
        "reliability_score",
        "verification_confirmations",
        "verification_prompts_sent",
        "is_demo_record",
        "approval_status",
        "readiness_updated_at",
        "physician_on_duty",
        "blood_bank_ready",
        "ventilators_available",
        "icu_beds_available",
    ):
        op.drop_column("hospitals", col)
