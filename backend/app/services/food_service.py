from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictException, NotFoundException
from app.models.food import FoodCategory, FoodItem, FoodPriceHistory
from app.models.record import DailyFoodRecord
from app.models.user import User
from app.schemas.food import (
    FoodCategoryCreate,
    FoodHistoryResponse,
    FoodItemCreate,
    FoodItemResponse,
    FoodItemUpdate,
    PaginatedFoodResponse,
    PriceHistoryItem,
)
from app.services.audit_service import log_audit


def _to_food_response(item: FoodItem, include_cost: bool = True) -> FoodItemResponse:
    return FoodItemResponse(
        id=item.id,
        category_id=item.category_id,
        category_name=item.category.name if item.category else "",
        name=item.name,
        sku_code=item.sku_code,
        meal_period=item.meal_period,
        serving_unit=item.serving_unit,
        selling_price=item.selling_price,
        cost_per_portion=item.cost_per_portion if include_cost else None,
        is_active=item.is_active,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def list_categories(db: Session) -> list[FoodCategory]:
    return db.query(FoodCategory).filter(FoodCategory.is_active == True).order_by(FoodCategory.name).all()


def create_category(db: Session, admin_user: User, payload: FoodCategoryCreate, ip_address: Optional[str] = None) -> FoodCategory:
    existing = db.query(FoodCategory).filter(func.lower(FoodCategory.name) == payload.name.strip().lower()).first()
    if existing:
        raise ConflictException("Food category already exists.")
    cat = FoodCategory(name=payload.name.strip(), description=payload.description, is_active=True)
    db.add(cat)
    db.flush()
    log_audit(db, user_id=admin_user.id, action="CREATE_CATEGORY", entity_type="food_category", entity_id=str(cat.id), details={"name": cat.name}, ip_address=ip_address)
    db.commit()
    db.refresh(cat)
    return cat


def list_foods(
    db: Session,
    *,
    include_cost: bool,
    page: int = 1,
    page_size: int = 50,
    category_id: Optional[int] = None,
    meal_period: Optional[str] = None,
    is_active: Optional[bool] = True,
    search: Optional[str] = None,
) -> PaginatedFoodResponse:
    query = db.query(FoodItem).options(joinedload(FoodItem.category)).filter(FoodItem.deleted_at.is_(None))
    if is_active is not None:
        query = query.filter(FoodItem.is_active == is_active)
    if category_id is not None:
        query = query.filter(FoodItem.category_id == category_id)
    if meal_period:
        query = query.filter(FoodItem.meal_period == meal_period)
    if search:
        query = query.filter(FoodItem.name.ilike(f"%{search.strip()}%"))

    total = query.count()
    items = query.order_by(FoodItem.name.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedFoodResponse(
        items=[_to_food_response(i, include_cost=include_cost) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


def create_food(db: Session, admin_user: User, payload: FoodItemCreate, ip_address: Optional[str] = None) -> FoodItemResponse:
    cat = db.query(FoodCategory).filter(FoodCategory.id == payload.category_id).first()
    if not cat:
        raise NotFoundException("Food category not found.")

    dup = (
        db.query(FoodItem)
        .filter(func.lower(FoodItem.name) == payload.name.strip().lower(), FoodItem.meal_period == payload.meal_period)
        .first()
    )
    if dup:
        raise ConflictException("A food item with this name and meal period already exists.")

    if payload.sku_code:
        if db.query(FoodItem).filter(FoodItem.sku_code == payload.sku_code.strip()).first():
            raise ConflictException("SKU code already exists.")

    item = FoodItem(
        category_id=payload.category_id,
        name=payload.name.strip(),
        sku_code=payload.sku_code.strip() if payload.sku_code else None,
        meal_period=payload.meal_period,
        serving_unit=payload.serving_unit,
        selling_price=payload.selling_price,
        cost_per_portion=payload.cost_per_portion,
        is_active=True,
    )
    db.add(item)
    db.flush()

    db.add(
        FoodPriceHistory(
            food_item_id=item.id,
            selling_price=item.selling_price,
            cost_per_portion=item.cost_per_portion,
            effective_from=date.today(),
            changed_by=admin_user.id,
        )
    )
    log_audit(db, user_id=admin_user.id, action="CREATE_FOOD", entity_type="food_item", entity_id=str(item.id), details={"name": item.name, "meal_period": item.meal_period}, ip_address=ip_address)
    db.commit()
    item = db.query(FoodItem).options(joinedload(FoodItem.category)).filter(FoodItem.id == item.id).one()
    return _to_food_response(item, include_cost=True)


def update_food(db: Session, admin_user: User, food_id: int, payload: FoodItemUpdate, ip_address: Optional[str] = None) -> FoodItemResponse:
    item = db.query(FoodItem).options(joinedload(FoodItem.category)).filter(FoodItem.id == food_id, FoodItem.deleted_at.is_(None)).first()
    if not item:
        raise NotFoundException("Food item not found.")

    price_changed = False
    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data:
        if not db.query(FoodCategory).filter(FoodCategory.id == data["category_id"]).first():
            raise NotFoundException("Food category not found.")

    if ("selling_price" in data and data["selling_price"] != item.selling_price) or (
        "cost_per_portion" in data and data["cost_per_portion"] != item.cost_per_portion
    ):
        price_changed = True

    for key, val in data.items():
        if key == "name" and val is not None:
            val = val.strip()
        setattr(item, key, val)

    if price_changed:
        db.add(
            FoodPriceHistory(
                food_item_id=item.id,
                selling_price=item.selling_price,
                cost_per_portion=item.cost_per_portion,
                effective_from=date.today(),
                changed_by=admin_user.id,
            )
        )

    log_audit(db, user_id=admin_user.id, action="UPDATE_FOOD", entity_type="food_item", entity_id=str(item.id), details={"fields": list(data.keys())}, ip_address=ip_address)
    db.commit()
    item = db.query(FoodItem).options(joinedload(FoodItem.category)).filter(FoodItem.id == item.id).one()
    return _to_food_response(item, include_cost=True)


def soft_delete_food(db: Session, admin_user: User, food_id: int, ip_address: Optional[str] = None) -> dict:
    item = db.query(FoodItem).filter(FoodItem.id == food_id, FoodItem.deleted_at.is_(None)).first()
    if not item:
        raise NotFoundException("Food item not found.")
    item.is_active = False
    item.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    log_audit(db, user_id=admin_user.id, action="DEACTIVATE_FOOD", entity_type="food_item", entity_id=str(item.id), details={"name": item.name}, ip_address=ip_address)
    db.commit()
    return {"message": f"Food item '{item.name}' deactivated."}


def get_food_history(db: Session, food_id: int) -> FoodHistoryResponse:
    item = db.query(FoodItem).options(joinedload(FoodItem.category), joinedload(FoodItem.price_history)).filter(FoodItem.id == food_id).first()
    if not item:
        raise NotFoundException("Food item not found.")

    agg = (
        db.query(
            func.count(DailyFoodRecord.id),
            func.coalesce(func.sum(DailyFoodRecord.quantity_prepared), 0),
            func.coalesce(func.sum(DailyFoodRecord.quantity_sold), 0),
            func.coalesce(func.sum(DailyFoodRecord.discarded_quantity), 0),
        )
        .filter(DailyFoodRecord.food_item_id == food_id)
        .one()
    )
    return FoodHistoryResponse(
        food=_to_food_response(item, include_cost=True),
        price_history=[
            PriceHistoryItem(
                id=ph.id,
                selling_price=ph.selling_price,
                cost_per_portion=ph.cost_per_portion,
                effective_from=ph.effective_from.isoformat(),
                created_at=ph.created_at,
            )
            for ph in item.price_history
        ],
        total_records=int(agg[0] or 0),
        total_prepared=Decimal(agg[1] or 0),
        total_sold=Decimal(agg[2] or 0),
        total_discarded=Decimal(agg[3] or 0),
    )

