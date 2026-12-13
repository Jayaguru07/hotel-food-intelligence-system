from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database.session import get_db
from app.models.user import User
from app.schemas.ml import PredictRequest, PredictionItemResponse, TrainModelRequest, TrainingRunResponse
from app.services import ml_service

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.post("/train", response_model=TrainingRunResponse)
def trigger_training(
    payload: TrainModelRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return ml_service.train_model(db, admin_user, source=payload.source, ip_address=ip)


@router.get("/models")
def get_models(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return ml_service.list_models(db)


@router.get("/model-performance")
def get_model_performance(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    data = ml_service.list_models(db)
    active = next((m for m in data["models"] if m.is_active), None)
    return {"active_model": active, "all_models": data["models"], "latest_run": data["training_runs"][0] if data["training_runs"] else None}


@router.post("/predict", response_model=List[PredictionItemResponse])
def run_predictions(
    payload: PredictRequest,
    request: Request,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ip = request.client.host if request.client else None
    return ml_service.generate_predictions(
        db,
        admin_user,
        horizon=payload.horizon,
        specific_date=payload.target_date,
        food_item_id=payload.food_item_id,
        ip_address=ip,
    )


@router.get("/predictions", response_model=List[PredictionItemResponse])
def get_predictions(
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    food_item_id: Optional[int] = Query(None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return ml_service.list_predictions(db, date_from=date_from, date_to=date_to, food_item_id=food_item_id)

