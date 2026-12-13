from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.staff import (
    PaginatedStaffResponse,
    StaffCreateRequest,
    StaffResponse,
    StaffStatusRequest,
    StaffUpdateRequest,
)
from app.services import staff_service

router = APIRouter(prefix="/staff", tags=["Staff Management"])


@router.get("", response_model=PaginatedStaffResponse)
def get_staff_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return staff_service.list_staff(db, page=page, page_size=page_size, search=search)


@router.post("", response_model=StaffResponse, status_code=201)
def create_staff_member(
    payload: StaffCreateRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return staff_service.create_staff(db, admin_user, payload, ip_address=ip)


@router.put("/{staff_id}", response_model=StaffResponse)
def update_staff_member(
    staff_id: int,
    payload: StaffUpdateRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return staff_service.update_staff(db, admin_user, staff_id, payload, ip_address=ip)


@router.patch("/{staff_id}/status", response_model=StaffResponse)
def toggle_staff_status(
    staff_id: int,
    payload: StaffStatusRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return staff_service.set_staff_status(db, admin_user, staff_id, payload.is_active, ip_address=ip)

