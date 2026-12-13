from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.record import DailyFoodRecord
from app.models.user import User
from app.schemas.record import (
    DailyRecordCreate,
    DailyRecordResponse,
    DailyRecordUpdate,
    PaginatedRecordsResponse,
)
from app.services import record_service

router = APIRouter(prefix="/records", tags=["Daily Food Records"])


@router.post("", response_model=DailyRecordResponse, status_code=201)
def create_record(
    payload: DailyRecordCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    rec = record_service.create_daily_record(db, current_user, payload, ip_address=ip)
    rec = (
        db.query(DailyFoodRecord)
        .options(joinedload(DailyFoodRecord.food_item), joinedload(DailyFoodRecord.wastage_record))
        .filter(DailyFoodRecord.id == rec.id)
        .one()
    )
    return record_service._to_record_response(
        rec,
        current_user.full_name,
        include_financials=(current_user.role.name == "admin"),
    )


@router.get("", response_model=PaginatedRecordsResponse)
def get_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    meal_period: Optional[str] = Query(None),
    flagged_only: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_service.list_records(
        db,
        current_user,
        page=page,
        page_size=page_size,
        date_from=date_from,
        date_to=date_to,
        food_item_id=food_item_id,
        meal_period=meal_period,
        flagged_only=flagged_only,
    )


@router.put("/{record_id}", response_model=DailyRecordResponse)
def update_record(
    record_id: int,
    payload: DailyRecordUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return record_service.update_daily_record(db, current_user, record_id, payload, ip_address=ip)


@router.get("/daily", response_model=PaginatedRecordsResponse)
def get_daily_records(
    business_date: date = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_service.list_records(
        db,
        current_user,
        page=1,
        page_size=200,
        date_from=business_date,
        date_to=business_date,
    )


@router.get("/monthly")
def get_monthly_records(
    year: int = Query(default_factory=lambda: date.today().year),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_service.get_monthly_record_summary(db, year, is_admin=(current_user.role.name == "admin"))


@router.get("/yearly")
def get_yearly_records(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return record_service.get_yearly_record_summary(db, is_admin=(current_user.role.name == "admin"))

