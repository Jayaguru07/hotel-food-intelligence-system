from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field, model_validator

from app.schemas.food import MealPeriodType


class DailyRecordCreate(BaseModel):
    business_date: date
    food_item_id: int
    meal_period: MealPeriodType
    quantity_prepared: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)
    quantity_sold: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)
    edible_leftover: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2)
    discarded_quantity: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2)
    usable_opening_stock: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2)
    is_stockout: bool = False
    stockout_time: Optional[time] = None
    wastage_reason: str = Field(default="overproduction", max_length=64)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_quantities(self):
        available = self.quantity_prepared + self.usable_opening_stock
        if self.quantity_sold > available:
            raise ValueError(
                f"quantity_sold ({self.quantity_sold}) cannot exceed available quantity ({available})."
            )
        if not self.is_stockout and self.stockout_time is not None:
            raise ValueError("stockout_time can only be set when is_stockout is true.")
        return self


class DailyRecordUpdate(BaseModel):
    quantity_prepared: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    quantity_sold: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    edible_leftover: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    discarded_quantity: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    usable_opening_stock: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_stockout: Optional[bool] = None
    stockout_time: Optional[time] = None
    wastage_reason: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = None


class DailyRecordResponse(BaseModel):
    id: int
    business_date: date
    food_item_id: int
    food_name: str
    serving_unit: str
    meal_period: str
    quantity_prepared: Decimal
    quantity_sold: Decimal
    edible_leftover: Decimal
    discarded_quantity: Decimal
    usable_opening_stock: Decimal
    is_stockout: bool
    stockout_time: Optional[time] = None
    unit_selling_price: Optional[Decimal] = None
    unit_cost: Optional[Decimal] = None
    sales_revenue: Optional[Decimal] = None
    estimated_wastage_cost: Optional[Decimal] = None
    wastage_percentage: Decimal
    is_flagged_inconsistent: bool
    inconsistency_note: Optional[str] = None
    notes: Optional[str] = None
    entered_by: int
    entered_by_name: str
    created_at: datetime
    updated_at: datetime


class PaginatedRecordsResponse(BaseModel):
    items: List[DailyRecordResponse]
    total: int
    page: int
    page_size: int

