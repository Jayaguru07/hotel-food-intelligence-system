from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.recommendation import (
    ApproveRecommendationRequest,
    GenerateRecommendationsRequest,
    RecommendationItemResponse,
    RejectRecommendationRequest,
)
from app.services import recommendation_service

router = APIRouter(prefix="/recommendations", tags=["Preparation Recommendations"])


@router.post("/generate", response_model=List[RecommendationItemResponse])
def generate(
    payload: GenerateRecommendationsRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return recommendation_service.generate_recommendations(
        db,
        admin_user,
        target_date=payload.target_date,
        food_item_id=payload.food_item_id,
        ip_address=ip,
    )


@router.get("", response_model=List[RecommendationItemResponse])
def get_recommendations(
    target_date: Optional[date] = Query(None),
    status: Optional[str] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return recommendation_service.list_recommendations(db, target_date=target_date, status=status)


@router.patch("/{rec_id}/approve", response_model=RecommendationItemResponse)
def approve(
    rec_id: int,
    payload: ApproveRecommendationRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return recommendation_service.approve_recommendation(db, admin_user, rec_id, payload, ip_address=ip)


@router.patch("/{rec_id}/reject", response_model=RecommendationItemResponse)
def reject(
    rec_id: int,
    payload: RejectRecommendationRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return recommendation_service.reject_recommendation(db, admin_user, rec_id, payload, ip_address=ip)

