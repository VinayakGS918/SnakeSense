import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.schemas.stock import (
    ExpiryAlertItem,
    HospitalStockDashboard,
    StockCreate,
    StockRead,
    StockUpdate,
)
from app.services.hospital_ranking import _ensure_utc, evaluate_hospital_stock


def _to_stock_read(
    batch: AntivenomStock,
    now: datetime,
    freshness_hours: int,
    expiry_alert_days: int,
) -> StockRead:
    today = now.date()
    days_until = (batch.expiry_date - today).days
    is_expired = days_until < 0
    is_expiring_soon = 0 <= days_until <= expiry_alert_days
    verified_utc = _ensure_utc(batch.verified_at)
    cutoff = now - timedelta(hours=freshness_hours)
    is_stale = verified_utc is None or verified_utc < cutoff

    return StockRead(
        id=batch.id,
        hospital_id=batch.hospital_id,
        product=batch.product,
        batch_no=batch.batch_no,
        expiry_date=batch.expiry_date,
        quantity=batch.quantity,
        verified_at=batch.verified_at,
        verified_by=batch.verified_by,
        notes=batch.notes,
        is_expired=is_expired,
        is_expiring_soon=is_expiring_soon,
        is_stale=is_stale,
        days_until_expiry=days_until,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
    )


def get_hospital_stock_dashboard(db: Session, hospital: Hospital) -> HospitalStockDashboard:
    settings = get_settings()
    now = datetime.now(UTC)
    batches = list(
        db.scalars(
            select(AntivenomStock)
            .where(AntivenomStock.hospital_id == hospital.id)
            .order_by(AntivenomStock.expiry_date.asc())
        ).all()
    )

    antivenom_status, fresh_vials, is_stale, last_verified, _, _ = evaluate_hospital_stock(
        batches, now, settings.STOCK_FRESHNESS_HOURS, settings.EXPIRY_ALERT_DAYS
    )
    today = now.date()
    total_valid_vials = sum(
        b.quantity for b in batches if b.expiry_date >= today and b.quantity > 0
    )

    stock_reads = [
        _to_stock_read(b, now, settings.STOCK_FRESHNESS_HOURS, settings.EXPIRY_ALERT_DAYS)
        for b in batches
    ]

    alerts: list[ExpiryAlertItem] = []
    for b in batches:
        if b.quantity <= 0:
            continue
        days = (b.expiry_date - today).days
        if days < 0:
            severity = "expired"
        elif days <= 7:
            severity = "critical_7d"
        elif days <= settings.EXPIRY_ALERT_DAYS:
            severity = "warning_30d"
        else:
            continue
        alerts.append(
            ExpiryAlertItem(
                stock_id=b.id,
                hospital_id=hospital.id,
                hospital_name=hospital.name,
                product=b.product,
                batch_no=b.batch_no,
                expiry_date=b.expiry_date,
                quantity=b.quantity,
                days_until_expiry=days,
                severity=severity,
            )
        )

    return HospitalStockDashboard(
        hospital_id=hospital.id,
        hospital_name=hospital.name,
        freshness_threshold_hours=settings.STOCK_FRESHNESS_HOURS,
        expiry_alert_days=settings.EXPIRY_ALERT_DAYS,
        total_valid_vials=total_valid_vials,
        fresh_valid_vials=fresh_vials,
        antivenom_status=antivenom_status,
        is_stock_stale=is_stale,
        last_verified_at=last_verified,
        batches=stock_reads,
        expiry_alerts=alerts,
    )


def create_stock_batch(
    db: Session,
    hospital: Hospital,
    payload: StockCreate,
    actor_user_id: uuid.UUID,
) -> StockRead:
    settings = get_settings()
    now = datetime.now(UTC)
    batch = AntivenomStock(
        hospital_id=hospital.id,
        product=payload.product,
        batch_no=payload.batch_no,
        expiry_date=payload.expiry_date,
        quantity=payload.quantity,
        notes=payload.notes,
        verified_at=now if payload.verify_now else None,
        verified_by=actor_user_id if payload.verify_now else None,
    )
    if payload.verify_now:
        hospital.last_confirmed_at = now
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return _to_stock_read(batch, now, settings.STOCK_FRESHNESS_HOURS, settings.EXPIRY_ALERT_DAYS)


def update_stock_batch(
    db: Session,
    hospital: Hospital,
    batch: AntivenomStock,
    payload: StockUpdate,
    actor_user_id: uuid.UUID,
) -> StockRead:
    settings = get_settings()
    now = datetime.now(UTC)
    if payload.product is not None:
        batch.product = payload.product
    if payload.batch_no is not None:
        batch.batch_no = payload.batch_no
    if payload.expiry_date is not None:
        batch.expiry_date = payload.expiry_date
    if payload.quantity is not None:
        batch.quantity = payload.quantity
    if payload.notes is not None:
        batch.notes = payload.notes
    if payload.verify_now:
        batch.verified_at = now
        batch.verified_by = actor_user_id
        hospital.last_confirmed_at = now
    batch.updated_at = now
    db.commit()
    db.refresh(batch)
    return _to_stock_read(batch, now, settings.STOCK_FRESHNESS_HOURS, settings.EXPIRY_ALERT_DAYS)


def verify_hospital_stock_now(
    db: Session,
    hospital: Hospital,
    actor_user_id: uuid.UUID,
) -> HospitalStockDashboard:
    """Record an explicit 'Verify Now' audit timestamp across the hospital and all its stock batches."""
    now = datetime.now(UTC)
    batches = list(
        db.scalars(select(AntivenomStock).where(AntivenomStock.hospital_id == hospital.id)).all()
    )
    for b in batches:
        b.verified_at = now
        b.verified_by = actor_user_id
        b.updated_at = now
    hospital.last_confirmed_at = now
    hospital.verification_confirmations = int(hospital.verification_confirmations or 0) + 1
    prompts = max(1, int(hospital.verification_prompts_sent or 0))
    denom = max(prompts, hospital.verification_confirmations)
    hospital.reliability_score = round(min(1.0, hospital.verification_confirmations / denom), 2)
    hospital.updated_at = now
    db.commit()
    return get_hospital_stock_dashboard(db, hospital)


def list_global_expiry_alerts(db: Session) -> list[ExpiryAlertItem]:
    settings = get_settings()
    today = datetime.now(UTC).date()
    rows = db.execute(
        select(AntivenomStock, Hospital.name)
        .join(Hospital, AntivenomStock.hospital_id == Hospital.id)
        .where(AntivenomStock.quantity > 0)
        .order_by(AntivenomStock.expiry_date.asc())
    ).all()

    alerts: list[ExpiryAlertItem] = []
    for batch, hosp_name in rows:
        days = (batch.expiry_date - today).days
        if days < 0:
            severity = "expired"
        elif days <= 7:
            severity = "critical_7d"
        elif days <= settings.EXPIRY_ALERT_DAYS:
            severity = "warning_30d"
        else:
            continue
        alerts.append(
            ExpiryAlertItem(
                stock_id=batch.id,
                hospital_id=batch.hospital_id,
                hospital_name=hosp_name,
                product=batch.product,
                batch_no=batch.batch_no,
                expiry_date=batch.expiry_date,
                quantity=batch.quantity,
                days_until_expiry=days,
                severity=severity,
            )
        )
    return alerts
