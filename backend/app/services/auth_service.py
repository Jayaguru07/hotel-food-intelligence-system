from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import BadRequestException, ConflictException, ForbiddenException
from app.core.security import create_access_token, hash_password, verify_password
from app.models.food import FoodCategory
from app.models.system import HotelSettings
from app.models.user import Role, User
from app.schemas.auth import AdminRegisterRequest, LoginRequest, UserProfile
from app.services.audit_service import log_audit

DEFAULT_CATEGORIES = [
    ("Breakfast", "Morning dishes such as Idly, Dosa, Pongal, Poori"),
    ("Lunch", "Midday meals, rice plates, biryanis, curries"),
    ("Dinner", "Evening and night dining items"),
    ("Snacks", "Light bites, tiffin items, evening snacks"),
    ("Beverages", "Hot and cold drinks such as Tea, Coffee, Juices"),
    ("Desserts", "Sweets and dessert items"),
]


def ensure_seed_metadata(db: Session) -> None:
    existing_roles = {r.name: r for r in db.query(Role).all()}
    if "admin" not in existing_roles:
        db.add(Role(name="admin", description="Hotel Administrator / Manager with full access"))
    if "staff" not in existing_roles:
        db.add(Role(name="staff", description="Kitchen / Operational Staff"))

    if db.query(HotelSettings).count() == 0:
        db.add(HotelSettings(hotel_name="Grand Horizon Hotel", holidays_json=[]))

    existing_cats = {c.name.lower() for c in db.query(FoodCategory).all()}
    for name, desc in DEFAULT_CATEGORIES:
        if name.lower() not in existing_cats:
            db.add(FoodCategory(name=name, description=desc, is_active=True))

    db.commit()


def admin_exists(db: Session) -> bool:
    ensure_seed_metadata(db)
    count = (
        db.query(func.count(User.id))
        .join(Role, User.role_id == Role.id)
        .filter(Role.name == "admin")
        .scalar()
    )
    return (count or 0) > 0


def to_user_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_active=user.is_active,
        can_import_excel=user.can_import_excel,
        can_edit_own_records=user.can_edit_own_records,
        last_login_at=user.last_login_at,
    )


def register_initial_admin(db: Session, payload: AdminRegisterRequest, ip_address: Optional[str] = None) -> tuple[str, UserProfile]:
    ensure_seed_metadata(db)
    if admin_exists(db):
        raise ForbiddenException("Initial administrator already exists. Public admin registration is disabled.")

    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise ConflictException("Username or email is already in use.")

    admin_role = db.query(Role).filter(Role.name == "admin").one()
    user = User(
        role_id=admin_role.id,
        username=payload.username.strip(),
        email=payload.email.strip().lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        can_import_excel=True,
        can_edit_own_records=True,
        last_login_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(user)
    db.flush()

    settings_row = db.query(HotelSettings).first()
    if settings_row and payload.hotel_name:
        settings_row.hotel_name = payload.hotel_name.strip()
        settings_row.updated_by = user.id

    log_audit(
        db,
        user_id=user.id,
        action="REGISTER_INITIAL_ADMIN",
        entity_type="user",
        entity_id=str(user.id),
        details={"username": user.username},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).one()

    token = create_access_token(subject=str(user.id), role=user.role.name)
    return token, to_user_profile(user)


def authenticate_user(db: Session, payload: LoginRequest, ip_address: Optional[str] = None) -> tuple[str, UserProfile]:
    ensure_seed_metadata(db)
    identifier = payload.identifier.strip()
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter((User.username == identifier) | (User.email == identifier.lower()))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise BadRequestException("Invalid username/email or password.")
    if not user.is_active:
        raise ForbiddenException("Your account has been deactivated. Contact the hotel administrator.")

    user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
    log_audit(
        db,
        user_id=user.id,
        action="LOGIN",
        entity_type="user",
        entity_id=str(user.id),
        details={"role": user.role.name},
        ip_address=ip_address,
    )
    db.commit()

    token = create_access_token(subject=str(user.id), role=user.role.name)
    return token, to_user_profile(user)

