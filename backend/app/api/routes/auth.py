from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AdminRegisterRequest,
    LoginRequest,
    SetupStatusResponse,
    TokenResponse,
    UserProfile,
)
from app.services.audit_service import log_audit
from app.services.auth_service import (
    admin_exists,
    authenticate_user,
    register_initial_admin,
    to_user_profile,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/setup-status", response_model=SetupStatusResponse)
def get_setup_status(db: Session = Depends(get_db)):
    return SetupStatusResponse(admin_exists=admin_exists(db))


@router.post("/register-admin", response_model=TokenResponse, status_code=201)
def register_admin(payload: AdminRegisterRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    token, user = register_initial_admin(db, payload, ip_address=ip)
    return TokenResponse(access_token=token, user=user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    token, user = authenticate_user(db, payload, ip_address=ip)
    return TokenResponse(access_token=token, user=user)


@router.post("/logout")
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ip = request.client.host if request.client else None
    log_audit(
        db,
        user_id=current_user.id,
        action="LOGOUT",
        entity_type="user",
        entity_id=str(current_user.id),
        ip_address=ip,
    )
    db.commit()
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserProfile)
def read_me(current_user: User = Depends(get_current_user)):
    return to_user_profile(current_user)

