from datetime import date
from typing import Any, List, Optional
from pydantic import BaseModel


class ItemMetric(BaseModel):
    food_item_id: int
    food_name: str
    meal_period: str
    serving_unit: str
    total_prepared: float
    total_sold: float
    total_leftover: float
    total_discarded: float
    wastage_percentage: float
    sales_revenue: Optional[float] = None
    prep_cost: Optional[float] = None
    wastage_cost: Optional[float] = None
    gross_contribution: Optional[float] = None


class TimeSeriesPoint(BaseModel):
    label: str
    prepared: float
    sold: float
    leftover: float
    discarded: float
    revenue: Optional[float] = None
    prep_cost: Optional[float] = None
    wastage_cost: Optional[float] = None
    gross_contribution: Optional[float] = None


class OverviewResponse(BaseModel):
    business_date: date
    today_prepared: float
    today_sold: float
    today_leftover: float
    today_wastage: float
    today_revenue: Optional[float] = None
    today_wastage_cost: Optional[float] = None
    best_selling_item: Optional[dict[str, Any]] = None
    lowest_selling_item: Optional[dict[str, Any]] = None
    tomorrow_predicted_demand: float
    tomorrow_recommended_prep: float
    daily_trend: List[TimeSeriesPoint]
    monthly_trend: List[TimeSeriesPoint]
    top_items: List[ItemMetric]
    least_items: List[ItemMetric]
    weekend_comparison: List[dict[str, Any]]
    financial_definitions: dict[str, str]


class DailyAnalyticsResponse(BaseModel):
    date_from: date
    date_to: date
    total_prepared: float
    total_sold: float
    total_leftover: float
    total_discarded: float
    sales_revenue: float
    prep_cost: float
    wastage_cost: float
    gross_contribution: float
    best_selling_item: Optional[ItemMetric] = None
    lowest_selling_item: Optional[ItemMetric] = None
    series: List[TimeSeriesPoint]
    financial_definitions: dict[str, str]


class MonthlyAnalyticsResponse(BaseModel):
    year: int
    month: int
    total_prepared: float
    total_sold: float
    total_leftover: float
    total_discarded: float
    sales_revenue: float
    prep_cost: float
    wastage_cost: float
    gross_contribution: float
    prev_month_comparison: Optional[dict[str, Any]] = None
    top_items: List[ItemMetric]
    least_items: List[ItemMetric]
    yearly_monthly_series: List[TimeSeriesPoint]


class YearlyAnalyticsResponse(BaseModel):
    year: int
    total_prepared: float
    total_sold: float
    total_discarded: float
    sales_revenue: float
    prep_cost: float
    wastage_cost: float
    gross_contribution: float
    yoy_comparison: Optional[dict[str, Any]] = None
    monthly_series: List[TimeSeriesPoint]
    best_selling_items: List[ItemMetric]


class WeekendItemComparison(BaseModel):
    food_item_id: int
    food_name: str
    meal_period: str
    weekday_avg: float
    saturday_avg: float
    sunday_avg: float
    weekend_avg: float
    pct_change: Optional[float] = None
    weekday_days: int
    weekend_days: int
    summary: str


class WeekendAnalyticsResponse(BaseModel):
    date_from: date
    date_to: date
    items: List[WeekendItemComparison]
    overall_weekday_avg_total: float
    overall_weekend_avg_total: float
    overall_pct_change: Optional[float] = None


class WastageAnalyticsResponse(BaseModel):
    date_from: date
    date_to: date
    total_discarded: float
    total_edible_leftover: float
    total_prepared: float
    overall_wastage_pct: float
    total_wastage_cost: float
    highest_wastage_items: List[ItemMetric]
    lowest_wastage_items: List[ItemMetric]
    trend_series: List[TimeSeriesPoint]
    insights: List[str]

