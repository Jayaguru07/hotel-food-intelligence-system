from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from sqlalchemy import extract, func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestException, ConflictException, ForbiddenException, NotFoundException
from app.models.food import FoodItem, FoodPriceHistory
from app.models.record import DailyFoodRecord, FoodWastageRecord
from app.models.user import User
from app.schemas.record import DailyRecordCreate, DailyRecordResponse, DailyRecordUpdate, PaginatedRecordsResponse
from app.services.audit_service import log_audit


def resolve_prices_for_date(db: Session, food: FoodItem, target_date: date) -> tuple[Decimal, Decimal]:
    hist = (
        db.query(FoodPriceHistory)
        .filter(FoodPriceHistory.food_item_id == food.id, FoodPriceHistory.effective_from <= target_date)
        .order_by(FoodPriceHistory.effective_from.desc(), FoodPriceHistory.id.desc())
        .first()
    )
    if hist:
        return hist.selling_price, hist.cost_per_portion
    return food.selling_price, food.cost_per_portion


def evaluate_consistency(
    quantity_prepared: Decimal,
    usable_opening_stock: Decimal,
    quantity_sold: Decimal,
    edible_leftover: Decimal,
    discarded_quantity: Decimal,
) -> tuple[bool, Optional[str]]:
    available = quantity_prepared + usable_opening_stock
    if quantity_sold > available:
        raise BadRequestException(f"Quantity sold ({quantity_sold}) cannot exceed available quantity ({available}).")

    accounted = quantity_sold + edible_leftover + discarded_quantity
    diff = abs(accounted - available)
    if accounted > available + Decimal("0.01"):
        return True, f"Sold + Leftover + Discarded ({accounted}) exceeds available stock ({available})."
    if available > Decimal("0") and diff > Decimal("0.01"):
        return True, f"Unaccounted difference of {diff} between available ({available}) and sold+leftover+discarded ({accounted})."
    return False, None


def compute_wastage_metrics(discarded: Decimal, prepared: Decimal, unit_cost: Decimal) -> tuple[Decimal, Decimal]:
    cost = (discarded * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if prepared > Decimal("0"):
        pct = ((discarded / prepared) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        pct = Decimal("0.00")
    return cost, min(pct, Decimal("999.99"))


def _to_record_response(rec: DailyFoodRecord, enterer_name: str, include_financials: bool) -> DailyRecordResponse:
    wastage_pct = rec.wastage_record.wastage_percentage if rec.wastage_record else Decimal("0.00")
    wastage_cost = rec.wastage_record.estimated_wastage_cost if rec.wastage_record else Decimal("0.00")
    revenue = (rec.quantity_sold * rec.unit_selling_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return DailyRecordResponse(
        id=rec.id,
        business_date=rec.business_date,
        food_item_id=rec.food_item_id,
        food_name=rec.food_item.name if rec.food_item else "",
        serving_unit=rec.food_item.serving_unit if rec.food_item else "portions",
        meal_period=rec.meal_period,
        quantity_prepared=rec.quantity_prepared,
        quantity_sold=rec.quantity_sold,
        edible_leftover=rec.edible_leftover,
        discarded_quantity=rec.discarded_quantity,
        usable_opening_stock=rec.usable_opening_stock,
        is_stockout=rec.is_stockout,
        stockout_time=rec.stockout_time,
        unit_selling_price=rec.unit_selling_price if include_financials else None,
        unit_cost=rec.unit_cost if include_financials else None,
        sales_revenue=revenue if include_financials else None,
        estimated_wastage_cost=wastage_cost if include_financials else None,
        wastage_percentage=wastage_pct,
        is_flagged_inconsistent=rec.is_flagged_inconsistent,
        inconsistency_note=rec.inconsistency_note,
        notes=rec.notes,
        entered_by=rec.entered_by,
        entered_by_name=enterer_name,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
    )


def create_daily_record(
    db: Session,
    current_user: User,
    payload: DailyRecordCreate,
    *,
    import_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    auto_commit: bool = True,
) -> DailyFoodRecord:
    food = db.query(FoodItem).filter(FoodItem.id == payload.food_item_id, FoodItem.deleted_at.is_(None)).first()
    if not food:
        raise NotFoundException("Food item not found.")

    dup = (
        db.query(DailyFoodRecord)
        .filter(
            DailyFoodRecord.business_date == payload.business_date,
            DailyFoodRecord.food_item_id == payload.food_item_id,
            DailyFoodRecord.meal_period == payload.meal_period,
        )
        .first()
    )
    if dup:
        raise ConflictException(
            f"Record already exists for {food.name} ({payload.meal_period}) on {payload.business_date}."
        )

    flagged, inconsistency_note = evaluate_consistency(
        payload.quantity_prepared,
        payload.usable_opening_stock,
        payload.quantity_sold,
        payload.edible_leftover,
        payload.discarded_quantity,
    )
    sell_price, unit_cost = resolve_prices_for_date(db, food, payload.business_date)

    rec = DailyFoodRecord(
        business_date=payload.business_date,
        food_item_id=payload.food_item_id,
        meal_period=payload.meal_period,
        quantity_prepared=payload.quantity_prepared,
        quantity_sold=payload.quantity_sold,
        edible_leftover=payload.edible_leftover,
        discarded_quantity=payload.discarded_quantity,
        usable_opening_stock=payload.usable_opening_stock,
        is_stockout=payload.is_stockout,
        stockout_time=payload.stockout_time,
        unit_selling_price=sell_price,
        unit_cost=unit_cost,
        is_flagged_inconsistent=flagged,
        inconsistency_note=inconsistency_note,
        notes=payload.notes,
        entered_by=current_user.id,
        import_id=import_id,
    )
    db.add(rec)
    db.flush()

    w_cost, w_pct = compute_wastage_metrics(payload.discarded_quantity, payload.quantity_prepared, unit_cost)
    db.add(
        FoodWastageRecord(
            daily_record_id=rec.id,
            business_date=payload.business_date,
            food_item_id=payload.food_item_id,
            meal_period=payload.meal_period,
            discarded_quantity=payload.discarded_quantity,
            edible_leftover=payload.edible_leftover,
            unit_cost=unit_cost,
            estimated_wastage_cost=w_cost,
            wastage_percentage=w_pct,
            wastage_reason=payload.wastage_reason,
            recorded_by=current_user.id,
        )
    )

    if auto_commit:
        log_audit(
            db,
            user_id=current_user.id,
            action="CREATE_DAILY_RECORD",
            entity_type="daily_food_record",
            entity_id=str(rec.id),
            details={"date": str(payload.business_date), "food_item_id": payload.food_item_id},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(rec)
    return rec


def update_daily_record(
    db: Session,
    current_user: User,
    record_id: int,
    payload: DailyRecordUpdate,
    ip_address: Optional[str] = None,
) -> DailyRecordResponse:
    rec = (
        db.query(DailyFoodRecord)
        .options(joinedload(DailyFoodRecord.food_item), joinedload(DailyFoodRecord.wastage_record))
        .filter(DailyFoodRecord.id == record_id)
        .first()
    )
    if not rec:
        raise NotFoundException("Daily record not found.")

    is_admin = current_user.role.name == "admin"
    if not is_admin:
        if rec.entered_by != current_user.id or not current_user.can_edit_own_records:
            raise ForbiddenException("You are not permitted to edit this record.")

    data = payload.model_dump(exclude_unset=True)
    wastage_reason = data.pop("wastage_reason", None)
    for k, v in data.items():
        setattr(rec, k, v)

    if not rec.is_stockout and rec.stockout_time is not None:
        raise BadRequestException("stockout_time can only be set when is_stockout is true.")

    flagged, note = evaluate_consistency(
        rec.quantity_prepared,
        rec.usable_opening_stock,
        rec.quantity_sold,
        rec.edible_leftover,
        rec.discarded_quantity,
    )
    rec.is_flagged_inconsistent = flagged
    rec.inconsistency_note = note
    rec.updated_by = current_user.id

    w_cost, w_pct = compute_wastage_metrics(rec.discarded_quantity, rec.quantity_prepared, rec.unit_cost)
    if rec.wastage_record:
        rec.wastage_record.discarded_quantity = rec.discarded_quantity
        rec.wastage_record.edible_leftover = rec.edible_leftover
        rec.wastage_record.estimated_wastage_cost = w_cost
        rec.wastage_record.wastage_percentage = w_pct
        if wastage_reason:
            rec.wastage_record.wastage_reason = wastage_reason
    else:
        db.add(
            FoodWastageRecord(
                daily_record_id=rec.id,
                business_date=rec.business_date,
                food_item_id=rec.food_item_id,
                meal_period=rec.meal_period,
                discarded_quantity=rec.discarded_quantity,
                edible_leftover=rec.edible_leftover,
                unit_cost=rec.unit_cost,
                estimated_wastage_cost=w_cost,
                wastage_percentage=w_pct,
                wastage_reason=wastage_reason or "overproduction",
                recorded_by=current_user.id,
            )
        )

    log_audit(
        db,
        user_id=current_user.id,
        action="UPDATE_DAILY_RECORD",
        entity_type="daily_food_record",
        entity_id=str(rec.id),
        details={"updated_fields": list(data.keys())},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(rec)
    enterer = db.query(User).filter(User.id == rec.entered_by).first()
    return _to_record_response(rec, enterer.full_name if enterer else "Unknown", include_financials=is_admin)


def list_records(
    db: Session,
    current_user: User,
    *,
    page: int = 1,
    page_size: int = 25,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    food_item_id: Optional[int] = None,
    meal_period: Optional[str] = None,
    flagged_only: bool = False,
) -> PaginatedRecordsResponse:
    is_admin = current_user.role.name == "admin"
    query = db.query(DailyFoodRecord).options(joinedload(DailyFoodRecord.food_item), joinedload(DailyFoodRecord.wastage_record))
    if not is_admin:
        query = query.filter(DailyFoodRecord.entered_by == current_user.id)
    if date_from:
        query = query.filter(DailyFoodRecord.business_date >= date_from)
    if date_to:
        query = query.filter(DailyFoodRecord.business_date <= date_to)
    if food_item_id:
        query = query.filter(DailyFoodRecord.food_item_id == food_item_id)
    if meal_period:
        query = query.filter(DailyFoodRecord.meal_period == meal_period)
    if flagged_only:
        query = query.filter(DailyFoodRecord.is_flagged_inconsistent == True)

    total = query.count()
    rows = query.order_by(DailyFoodRecord.business_date.desc(), DailyFoodRecord.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    user_ids = {r.entered_by for r in rows}
    users_map = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}

    return PaginatedRecordsResponse(
        items=[_to_record_response(r, users_map.get(r.entered_by, "Unknown"), include_financials=is_admin) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_monthly_record_summary(db: Session, year: int, is_admin: bool):
    rows = (
        db.query(
            extract("month", DailyFoodRecord.business_date).label("month"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_prepared), 0).label("prepared"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_sold), 0).label("sold"),
            func.coalesce(func.sum(DailyFoodRecord.edible_leftover), 0).label("leftover"),
            func.coalesce(func.sum(DailyFoodRecord.discarded_quantity), 0).label("discarded"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_sold * DailyFoodRecord.unit_selling_price), 0).label("revenue"),
            func.coalesce(func.sum(DailyFoodRecord.discarded_quantity * DailyFoodRecord.unit_cost), 0).label("wastage_cost"),
        )
        .filter(extract("year", DailyFoodRecord.business_date) == year)
        .group_by(extract("month", DailyFoodRecord.business_date))
        .order_by(extract("month", DailyFoodRecord.business_date))
        .all()
    )
    return [
        {
            "year": year,
            "month": int(r.month),
            "prepared": float(r.prepared),
            "sold": float(r.sold),
            "leftover": float(r.leftover),
            "discarded": float(r.discarded),
            "revenue": float(r.revenue) if is_admin else None,
            "wastage_cost": float(r.wastage_cost) if is_admin else None,
        }
        for r in rows
    ]


def get_yearly_record_summary(db: Session, is_admin: bool):
    rows = (
        db.query(
            extract("year", DailyFoodRecord.business_date).label("year"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_prepared), 0).label("prepared"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_sold), 0).label("sold"),
            func.coalesce(func.sum(DailyFoodRecord.edible_leftover), 0).label("leftover"),
            func.coalesce(func.sum(DailyFoodRecord.discarded_quantity), 0).label("discarded"),
            func.coalesce(func.sum(DailyFoodRecord.quantity_sold * DailyFoodRecord.unit_selling_price), 0).label("revenue"),
            func.coalesce(func.sum(DailyFoodRecord.discarded_quantity * DailyFoodRecord.unit_cost), 0).label("wastage_cost"),
        )
        .group_by(extract("year", DailyFoodRecord.business_date))
        .order_by(extract("year", DailyFoodRecord.business_date))
        .all()
    )
    return [
        {
            "year": int(r.year),
            "prepared": float(r.prepared),
            "sold": float(r.sold),
            "leftover": float(r.leftover),
            "discarded": float(r.discarded),
            "revenue": float(r.revenue) if is_admin else None,
            "wastage_cost": float(r.wastage_cost) if is_admin else None,
        }
        for r in rows
    ]

