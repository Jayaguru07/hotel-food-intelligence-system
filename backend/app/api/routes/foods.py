from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.food import (
    FoodCategoryCreate,
    FoodCategoryResponse,
    FoodHistoryResponse,
    FoodItemCreate,
    FoodItemResponse,
    FoodItemUpdate,
    PaginatedFoodResponse,
)
from app.services import food_service

router = APIRouter(prefix="/foods", tags=["Food Management"])


@router.get("/categories", response_model=List[FoodCategoryResponse])
def get_categories(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return food_service.list_categories(db)


@router.post("/categories", response_model=FoodCategoryResponse, status_code=201)
def add_category(
    payload: FoodCategoryCreate,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return food_service.create_category(db, admin_user, payload, ip_address=ip)


@router.get("", response_model=PaginatedFoodResponse)
def get_foods(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    category_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(True),
    search: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    is_admin = current_user.role.name == "admin"
    return food_service.list_foods(
        db,
        include_cost=is_admin,
        page=page,
        page_size=page_size,
        category_id=category_id,
        meal_period=meal_period,
        is_active=is_active,
        search=search,
    )


@router.post("", response_model=FoodItemResponse, status_code=201)
def create_food_item(
    payload: FoodItemCreate,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return food_service.create_food(db, admin_user, payload, ip_address=ip)


@router.put("/{food_id}", response_model=FoodItemResponse)
def update_food_item(
    food_id: int,
    payload: FoodItemUpdate,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return food_service.update_food(db, admin_user, food_id, payload, ip_address=ip)


@router.delete("/{food_id}")
def delete_food_item(
    food_id: int,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return food_service.soft_delete_food(db, admin_user, food_id, ip_address=ip)


@router.get("/{food_id}/history", response_model=FoodHistoryResponse)
def get_food_item_history(
    food_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return food_service.get_food_history(db, food_id)

