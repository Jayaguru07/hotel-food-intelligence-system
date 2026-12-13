from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.analytics import (
    DailyAnalyticsResponse,
    ItemMetric,
    MonthlyAnalyticsResponse,
    OverviewResponse,
    WastageAnalyticsResponse,
    WeekendAnalyticsResponse,
    YearlyAnalyticsResponse,
)
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=OverviewResponse)
def analytics_overview(
    target_date: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_overview(
        db,
        is_admin=(current_user.role.name == "admin"),
        target_date=target_date,
        food_item_id=food_item_id,
    )


@router.get("/daily", response_model=DailyAnalyticsResponse)
def analytics_daily(
    date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=13)),
    date_to: date = Query(default_factory=date.today),
    food_item_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_daily_analytics(
        db, date_from=date_from, date_to=date_to, food_item_id=food_item_id, meal_period=meal_period
    )


@router.get("/monthly", response_model=MonthlyAnalyticsResponse)
def analytics_monthly(
    year: int = Query(default_factory=lambda: date.today().year),
    month: int = Query(default_factory=lambda: date.today().month, ge=1, le=12),
    food_item_id: Optional[int] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_monthly_analytics(db, year=year, month=month, food_item_id=food_item_id)


@router.get("/yearly", response_model=YearlyAnalyticsResponse)
def analytics_yearly(
    year: int = Query(default_factory=lambda: date.today().year),
    food_item_id: Optional[int] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_yearly_analytics(db, year=year, food_item_id=food_item_id)


@router.get("/weekend", response_model=WeekendAnalyticsResponse)
def analytics_weekend(
    date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=59)),
    date_to: date = Query(default_factory=date.today),
    food_item_id: Optional[int] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_weekend_analytics(db, date_from=date_from, date_to=date_to, food_item_id=food_item_id)


@router.get("/wastage", response_model=WastageAnalyticsResponse)
def analytics_wastage(
    date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=29)),
    date_to: date = Query(default_factory=date.today),
    food_item_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_wastage_analytics(
        db, date_from=date_from, date_to=date_to, food_item_id=food_item_id, meal_period=meal_period
    )


@router.get("/food-performance", response_model=List[ItemMetric])
def analytics_food_performance(
    date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=29)),
    date_to: date = Query(default_factory=date.today),
    meal_period: Optional[str] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.get_food_performance(db, date_from=date_from, date_to=date_to, meal_period=meal_period)

