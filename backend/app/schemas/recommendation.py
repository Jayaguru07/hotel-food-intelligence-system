from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class GenerateRecommendationsRequest(BaseModel):
    target_date: Optional[date] = None
    food_item_id: Optional[int] = None


class ApproveRecommendationRequest(BaseModel):
    approved_quantity: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    actual_prepared_quantity: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    notes: Optional[str] = None


class RejectRecommendationRequest(BaseModel):
    reason: Optional[str] = Field(default="Rejected by administrator", max_length=255)


class RecommendationItemResponse(BaseModel):
    id: int
    target_date: date
    food_item_id: int
    food_name: str
    serving_unit: str
    meal_period: str
    predicted_demand: float
    safety_buffer: float
    usable_opening_stock: float
    recommended_quantity: float
    approved_quantity: Optional[float] = None
    actual_prepared_quantity: Optional[float] = None
    status: str
    explanation: str
    factors_json: Optional[dict[str, Any]] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

