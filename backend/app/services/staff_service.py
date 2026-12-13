from typing import Optional
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictException, NotFoundException
from app.core.security import hash_password
from app.models.user import Role, User
from app.schemas.staff import PaginatedStaffResponse, StaffCreateRequest, StaffResponse, StaffUpdateRequest
from app.services.audit_service import log_audit


def _to_staff_response(user: User) -> StaffResponse:
    return StaffResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_active=user.is_active,
        can_import_excel=user.can_import_excel,
        can_edit_own_records=user.can_edit_own_records,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def list_staff(db: Session, page: int = 1, page_size: int = 20, search: Optional[str] = None) -> PaginatedStaffResponse:
    query = (
        db.query(User)
        .options(joinedload(User.role))
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "staff")
    )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(User.username.ilike(term), User.full_name.ilike(term), User.email.ilike(term))
        )
    total = query.count()
    rows = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedStaffResponse(
        items=[_to_staff_response(u) for u in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


def create_staff(db: Session, admin_user: User, payload: StaffCreateRequest, ip_address: Optional[str] = None) -> StaffResponse:
    if db.query(User).filter((User.username == payload.username.strip()) | (User.email == payload.email.lower())).first():
        raise ConflictException("A user with this username or email already exists.")

    staff_role = db.query(Role).filter(Role.name == "staff").one()
    user = User(
        role_id=staff_role.id,
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        can_import_excel=payload.can_import_excel,
        can_edit_own_records=payload.can_edit_own_records,
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        user_id=admin_user.id,
        action="CREATE_STAFF",
        entity_type="user",
        entity_id=str(user.id),
        details={"username": user.username, "can_import_excel": user.can_import_excel},
        ip_address=ip_address,
    )
    db.commit()
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).one()
    return _to_staff_response(user)


def update_staff(db: Session, admin_user: User, staff_id: int, payload: StaffUpdateRequest, ip_address: Optional[str] = None) -> StaffResponse:
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .join(Role, User.role_id == Role.id)
        .filter(User.id == staff_id, Role.name == "staff")
        .first()
    )
    if not user:
        raise NotFoundException("Staff member not found.")

    if payload.email is not None:
        normalized_email = payload.email.strip().lower()
        conflict = db.query(User).filter(User.email == normalized_email, User.id != staff_id).first()
        if conflict:
            raise ConflictException("Email is already assigned to another user.")
        user.email = normalized_email
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.can_import_excel is not None:
        user.can_import_excel = payload.can_import_excel
    if payload.can_edit_own_records is not None:
        user.can_edit_own_records = payload.can_edit_own_records

    log_audit(
        db,
        user_id=admin_user.id,
        action="UPDATE_STAFF",
        entity_type="user",
        entity_id=str(user.id),
        details={"full_name": user.full_name, "can_import_excel": user.can_import_excel, "can_edit_own_records": user.can_edit_own_records},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return _to_staff_response(user)


def set_staff_status(db: Session, admin_user: User, staff_id: int, is_active: bool, ip_address: Optional[str] = None) -> StaffResponse:
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .join(Role, User.role_id == Role.id)
        .filter(User.id == staff_id, Role.name == "staff")
        .first()
    )
    if not user:
        raise NotFoundException("Staff member not found.")

    user.is_active = is_active
    log_audit(
        db,
        user_id=admin_user.id,
        action="UPDATE_STAFF_STATUS",
        entity_type="user",
        entity_id=str(user.id),
        details={"is_active": is_active},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return _to_staff_response(user)

