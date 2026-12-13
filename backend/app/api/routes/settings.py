from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models.system import AuditLog, HotelSettings
from app.models.user import User
from app.schemas.settings import (
    AuditLogItem,
    HotelSettingsResponse,
    HotelSettingsUpdate,
    PaginatedAuditLogsResponse,
)
from app.services.audit_service import log_audit
from app.services.auth_service import ensure_seed_metadata

router = APIRouter(prefix="/settings", tags=["Settings & Audit"])


@router.get("", response_model=HotelSettingsResponse)
def get_hotel_settings(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_seed_metadata(db)
    row = db.query(HotelSettings).first()
    return HotelSettingsResponse(
        id=row.id,
        hotel_name=row.hotel_name,
        currency_symbol=row.currency_symbol,
        currency_code=row.currency_code,
        default_safety_buffer_pct=row.default_safety_buffer_pct,
        stockout_risk_weight=row.stockout_risk_weight,
        wastage_penalty_weight=row.wastage_penalty_weight,
        allow_leftover_reuse=row.allow_leftover_reuse,
        min_days_for_hotel_ml=row.min_days_for_hotel_ml,
        holidays_json=row.holidays_json or [],
        updated_at=row.updated_at,
    )


@router.put("", response_model=HotelSettingsResponse)
def update_hotel_settings(
    payload: HotelSettingsUpdate,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ensure_seed_metadata(db)
    row = db.query(HotelSettings).first()
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(row, k, v)
    row.updated_by = admin_user.id

    log_audit(
        db,
        user_id=admin_user.id,
        action="UPDATE_SETTINGS",
        entity_type="hotel_settings",
        entity_id=str(row.id),
        details={"updated_fields": list(data.keys())},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(row)
    return HotelSettingsResponse(
        id=row.id,
        hotel_name=row.hotel_name,
        currency_symbol=row.currency_symbol,
        currency_code=row.currency_code,
        default_safety_buffer_pct=row.default_safety_buffer_pct,
        stockout_risk_weight=row.stockout_risk_weight,
        wastage_penalty_weight=row.wastage_penalty_weight,
        allow_leftover_reuse=row.allow_leftover_reuse,
        min_days_for_hotel_ml=row.min_days_for_hotel_ml,
        holidays_json=row.holidays_json or [],
        updated_at=row.updated_at,
    )


@router.get("/audit-logs", response_model=PaginatedAuditLogsResponse)
def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total = db.query(AuditLog).count()
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    user_ids = {l.user_id for l in logs if l.user_id is not None}
    usernames = {}
    if user_ids:
        for u in db.query(User.id, User.username).filter(User.id.in_(user_ids)).all():
            usernames[u.id] = u.username
    return PaginatedAuditLogsResponse(
        items=[
            AuditLogItem(
                id=l.id,
                user_id=l.user_id,
                username=usernames.get(l.user_id),
                action=l.action,
                entity_type=l.entity_type,
                entity_id=l.entity_id,
                details_json=l.details_json,
                ip_address=l.ip_address,
                created_at=l.created_at,
            )
            for l in logs
        ],
        total=total,
        page=page,
        page_size=page_size,
    )

