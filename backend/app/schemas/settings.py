from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class HotelSettingsResponse(BaseModel):
    id: int
    hotel_name: str
    currency_symbol: str
    currency_code: str
    default_safety_buffer_pct: Decimal
    stockout_risk_weight: Decimal
    wastage_penalty_weight: Decimal
    allow_leftover_reuse: bool
    min_days_for_hotel_ml: int
    holidays_json: List[str] = []
    updated_at: datetime

    model_config = {"from_attributes": True}


class HotelSettingsUpdate(BaseModel):
    hotel_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    currency_symbol: Optional[str] = Field(default=None, min_length=1, max_length=8)
    currency_code: Optional[str] = Field(default=None, min_length=2, max_length=8)
    default_safety_buffer_pct: Optional[Decimal] = Field(default=None, ge=0, le=50)
    stockout_risk_weight: Optional[Decimal] = Field(default=None, ge=0, le=5)
    wastage_penalty_weight: Optional[Decimal] = Field(default=None, ge=0, le=5)
    allow_leftover_reuse: Optional[bool] = None
    min_days_for_hotel_ml: Optional[int] = Field(default=None, ge=7, le=90)
    holidays_json: Optional[List[str]] = None


class AuditLogItem(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details_json: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime


class PaginatedAuditLogsResponse(BaseModel):
    items: List[AuditLogItem]
    total: int
    page: int
    page_size: int

