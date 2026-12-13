from datetime import datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

MealPeriodType = Literal["breakfast", "lunch", "dinner", "snacks", "all_day"]
ServingUnitType = Literal["portions", "kg", "litres"]


class FoodCategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=64)
    description: Optional[str] = Field(default=None, max_length=255)


class FoodCategoryResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    is_active: bool

    model_config = {"from_attributes": True}


class FoodItemCreate(BaseModel):
    category_id: int
    name: str = Field(..., min_length=2, max_length=120)
    sku_code: Optional[str] = Field(default=None, max_length=32)
    meal_period: MealPeriodType
    serving_unit: ServingUnitType = "portions"
    selling_price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    cost_per_portion: Decimal = Field(..., ge=0, max_digits=10, decimal_places=2)


class FoodItemUpdate(BaseModel):
    category_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    sku_code: Optional[str] = Field(default=None, max_length=32)
    meal_period: Optional[MealPeriodType] = None
    serving_unit: Optional[ServingUnitType] = None
    selling_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    cost_per_portion: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: Optional[bool] = None


class FoodItemResponse(BaseModel):
    id: int
    category_id: int
    category_name: str
    name: str
    sku_code: Optional[str] = None
    meal_period: str
    serving_unit: str
    selling_price: Decimal
    cost_per_portion: Optional[Decimal] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PaginatedFoodResponse(BaseModel):
    items: List[FoodItemResponse]
    total: int
    page: int
    page_size: int


class PriceHistoryItem(BaseModel):
    id: int
    selling_price: Decimal
    cost_per_portion: Decimal
    effective_from: str
    created_at: datetime


class FoodHistoryResponse(BaseModel):
    food: FoodItemResponse
    price_history: List[PriceHistoryItem]
    total_records: int
    total_prepared: Decimal
    total_sold: Decimal
    total_discarded: Decimal

