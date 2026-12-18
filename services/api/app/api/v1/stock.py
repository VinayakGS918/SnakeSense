import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_hospital_access, require_roles
from app.core.database import get_db
from app.core.redis_client import cache_client
from app.models.antivenom_stock import AntivenomStock
from app.models.hospital import Hospital
from app.models.user import User, UserRole
from app.schemas.stock import (
    ExpiryAlertItem,
    HospitalStockDashboard,
    StockCreate,
    StockRead,
    StockUpdate,
)
from app.services.stock_service import (
    create_stock_batch,
    get_hospital_stock_dashboard,
    list_global_expiry_alerts,
    update_stock_batch,
    verify_hospital_stock_now,
)

router = APIRouter(tags=["Antivenom Stock"])


@router.get("/hospitals/{hospital_id}/stock", response_model=HospitalStockDashboard)
def read_hospital_stock(
    hospital_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> HospitalStockDashboard:
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")
    return get_hospital_stock_dashboard(db, hospital)


@router.post(
    "/hospitals/{hospital_id}/stock",
    response_model=StockRead,
    status_code=status.HTTP_201_CREATED,
)
def add_stock_batch(
    hospital_id: uuid.UUID,
    payload: StockCreate,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> StockRead:
    user, hospital = access
    res = create_stock_batch(db, hospital, payload, user.id)
    cache_client.delete_prefix("nearby:")
    return res


@router.patch("/hospitals/{hospital_id}/stock/{batch_id}", response_model=StockRead)
def patch_stock_batch(
    hospital_id: uuid.UUID,
    batch_id: uuid.UUID,
    payload: StockUpdate,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> StockRead:
    user, hospital = access
    batch = db.get(AntivenomStock, batch_id)
    if batch is None or batch.hospital_id != hospital.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock batch not found")
    res = update_stock_batch(db, hospital, batch, payload, user.id)
    cache_client.delete_prefix("nearby:")
    return res


@router.delete("/hospitals/{hospital_id}/stock/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_stock_batch(
    hospital_id: uuid.UUID,
    batch_id: uuid.UUID,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> None:
    _user, hospital = access
    batch = db.get(AntivenomStock, batch_id)
    if batch is None or batch.hospital_id != hospital.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock batch not found")
    db.delete(batch)
    db.commit()
    cache_client.delete_prefix("nearby:")


@router.post("/hospitals/{hospital_id}/stock/verify-now", response_model=HospitalStockDashboard)
def verify_now(
    hospital_id: uuid.UUID,
    access: tuple[User, Hospital] = Depends(require_hospital_access),
    db: Session = Depends(get_db),
) -> HospitalStockDashboard:
    user, hospital = access
    res = verify_hospital_stock_now(db, hospital, user.id)
    cache_client.delete_prefix("nearby:")
    return res


@router.get("/stock/expiry-alerts", response_model=list[ExpiryAlertItem])
def get_expiry_alerts(
    _staff: User = Depends(require_roles(UserRole.HOSPITAL_STAFF, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[ExpiryAlertItem]:
    alerts = list_global_expiry_alerts(db)
    if _staff.role == UserRole.HOSPITAL_STAFF and _staff.hospital_id is not None:
        return [a for a in alerts if a.hospital_id == _staff.hospital_id]
    return alerts
