from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, Literal, Optional
from pydantic import BaseModel, Field


class TrainModelRequest(BaseModel):
    source: Literal["public_bootstrap", "hotel_specific"] = "hotel_specific"


class PredictRequest(BaseModel):
    horizon: Literal["tomorrow", "next_3_days", "next_7_days", "specific_date"] = "tomorrow"
    target_date: Optional[date] = None
    food_item_id: Optional[int] = None


class ModelVersionResponse(BaseModel):
    id: int
    model_name: str
    version: str
    data_source_type: str
    training_dataset: str
    training_rows: int
    mae: float
    rmse: float
    wape: float
    baseline_mae: Optional[float] = None
    feature_list_json: List[str]
    metrics_json: dict[str, Any]
    artifact_path: str
    is_active: bool
    trained_at: datetime


class TrainingRunResponse(BaseModel):
    id: int
    data_source_type: str
    status: str
    candidate_models_json: Optional[Any] = None
    promoted_model_version_id: Optional[int] = None
    notes: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class PredictionItemResponse(BaseModel):
    id: int
    target_date: date
    food_item_id: int
    food_name: str
    serving_unit: str
    meal_period: str
    model_version: Optional[str] = None
    prediction_mode: str
    predicted_demand: float
    prediction_lower: Optional[float] = None
    prediction_upper: Optional[float] = None
    historical_avg: Optional[float] = None
    comparable_weekday_avg: Optional[float] = None
    demand_change_pct: Optional[float] = None
    confidence_level: str
    explanation: str
    created_at: datetime

