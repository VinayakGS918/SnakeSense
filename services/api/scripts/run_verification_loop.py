"""Scheduled cron job for >24h stale antivenom stock SMS/WhatsApp verification prompts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.api.v1.admin_ops import _compute_reliability
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.dispatch import record_dpdp_audit
from app.core.security import create_access_token
from app.core.sms import get_sms_provider
from app.models.hospital import Hospital


def run_stale_stock_verification_loop() -> int:
    """Scan active approved hospitals with stock unverified > threshold and dispatch confirmation links."""
    Base.metadata.create_all(bind=engine)
    settings = get_settings()
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=settings.STOCK_FRESHNESS_HOURS)
    db = SessionLocal()
    sent = 0
    try:
        hospitals = list(
            db.scalars(
                select(Hospital).where(
                    Hospital.is_active.is_(True),
                    Hospital.approval_status == "approved",
                    Hospital.is_demo_record.is_(False),
                )
            ).all()
        )
        sms = get_sms_provider()
        for h in hospitals:
            lc = h.last_confirmed_at
            if lc is not None and lc.tzinfo is None:
                lc = lc.replace(tzinfo=UTC)
            if lc is not None and lc >= cutoff:
                continue

            target = h.sms_alert_number or h.phone_primary
            token = create_access_token(
                subject=str(h.id),
                role="stock_verify_link",
                extra={"purpose": "stock_confirm"},
            )
            msg = (
                f"SnakeSense 24h Verification ({h.name}): Antivenom counts are stale. "
                f"Tap to confirm counts: /verify-stock?token={token}"
            )
            res = sms.send_sms(target, msg)
            h.verification_prompts_sent = int(h.verification_prompts_sent or 0) + 1
            h.reliability_score = _compute_reliability(h)
            if res.delivered:
                sent += 1

        record_dpdp_audit(
            db,
            action="scheduled_stock_verification_loop",
            resource_type="stock_loop",
            resource_id=str(now.date()),
            details={"prompts_sent": sent},
        )
        db.commit()
        print(f"Verification loop finished: sent {sent} prompt(s).")
        return sent
    finally:
        db.close()


if __name__ == "__main__":
    run_stale_stock_verification_loop()
