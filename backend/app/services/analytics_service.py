from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Optional
from sqlalchemy import extract, func
from sqlalchemy.orm import Session, joinedload

from app.models.ml import PredictionRecord
from app.models.record import DailyFoodRecord
from app.models.recommendation import RecommendationRecord
from app.schemas.analytics import (
    DailyAnalyticsResponse,
    ItemMetric,
    MonthlyAnalyticsResponse,
    OverviewResponse,
    TimeSeriesPoint,
    WastageAnalyticsResponse,
    WeekendAnalyticsResponse,
    WeekendItemComparison,
    YearlyAnalyticsResponse,
)

FINANCIAL_DEFINITIONS = {
    "sales_revenue": "Quantity Sold × Unit Selling Price (snapshot on transaction date)",
    "estimated_preparation_cost": "Quantity Prepared × Estimated Cost per Portion",
    "estimated_discarded_food_cost": "Discarded Quantity × Estimated Cost per Portion",
    "estimated_gross_contribution": "Sales Revenue − Estimated Preparation Cost (excludes fixed overheads such as rent, labor, and utilities; not net profit)",
    "wastage_percentage": "(Discarded Quantity ÷ Quantity Prepared) × 100",
}


def _filtered_records(
    db: Session,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    food_item_id: Optional[int] = None,
    meal_period: Optional[str] = None,
) -> list[DailyFoodRecord]:
    q = db.query(DailyFoodRecord).options(joinedload(DailyFoodRecord.food_item))
    if date_from:
        q = q.filter(DailyFoodRecord.business_date >= date_from)
    if date_to:
        q = q.filter(DailyFoodRecord.business_date <= date_to)
    if food_item_id:
        q = q.filter(DailyFoodRecord.food_item_id == food_item_id)
    if meal_period:
        q = q.filter(DailyFoodRecord.meal_period == meal_period)
    return q.order_by(DailyFoodRecord.business_date.asc()).all()


def _aggregate_items(records: list[DailyFoodRecord], include_financials: bool = True) -> list[ItemMetric]:
    buckets: dict[int, dict[str, Any]] = {}
    for r in records:
        b = buckets.setdefault(
            r.food_item_id,
            {
                "food_item_id": r.food_item_id,
                "food_name": r.food_item.name if r.food_item else f"Item {r.food_item_id}",
                "meal_period": r.meal_period,
                "serving_unit": r.food_item.serving_unit if r.food_item else "portions",
                "prepared": 0.0,
                "sold": 0.0,
                "leftover": 0.0,
                "discarded": 0.0,
                "revenue": 0.0,
                "prep_cost": 0.0,
                "wastage_cost": 0.0,
            },
        )
        prep = float(r.quantity_prepared)
        sold = float(r.quantity_sold)
        left = float(r.edible_leftover)
        disc = float(r.discarded_quantity)
        price = float(r.unit_selling_price)
        cost = float(r.unit_cost)

        b["prepared"] += prep
        b["sold"] += sold
        b["leftover"] += left
        b["discarded"] += disc
        b["revenue"] += sold * price
        b["prep_cost"] += prep * cost
        b["wastage_cost"] += disc * cost

    metrics: list[ItemMetric] = []
    for b in buckets.values():
        w_pct = round((b["discarded"] / b["prepared"]) * 100, 2) if b["prepared"] > 0 else 0.0
        rev = round(b["revenue"], 2)
        pcost = round(b["prep_cost"], 2)
        wcost = round(b["wastage_cost"], 2)
        metrics.append(
            ItemMetric(
                food_item_id=b["food_item_id"],
                food_name=b["food_name"],
                meal_period=b["meal_period"],
                serving_unit=b["serving_unit"],
                total_prepared=round(b["prepared"], 2),
                total_sold=round(b["sold"], 2),
                total_leftover=round(b["leftover"], 2),
                total_discarded=round(b["discarded"], 2),
                wastage_percentage=w_pct,
                sales_revenue=rev if include_financials else None,
                prep_cost=pcost if include_financials else None,
                wastage_cost=wcost if include_financials else None,
                gross_contribution=round(rev - pcost, 2) if include_financials else None,
            )
        )
    return metrics


def _aggregate_series(records: list[DailyFoodRecord], bucket_fn, include_financials: bool = True) -> list[TimeSeriesPoint]:
    buckets: dict[str, dict[str, float]] = {}
    for r in records:
        key = bucket_fn(r.business_date)
        b = buckets.setdefault(
            key,
            {"prepared": 0.0, "sold": 0.0, "leftover": 0.0, "discarded": 0.0, "revenue": 0.0, "prep_cost": 0.0, "wastage_cost": 0.0},
        )
        prep = float(r.quantity_prepared)
        sold = float(r.quantity_sold)
        disc = float(r.discarded_quantity)
        b["prepared"] += prep
        b["sold"] += sold
        b["leftover"] += float(r.edible_leftover)
        b["discarded"] += disc
        b["revenue"] += sold * float(r.unit_selling_price)
        b["prep_cost"] += prep * float(r.unit_cost)
        b["wastage_cost"] += disc * float(r.unit_cost)

    result: list[TimeSeriesPoint] = []
    for key in sorted(buckets.keys()):
        b = buckets[key]
        rev = round(b["revenue"], 2)
        pcost = round(b["prep_cost"], 2)
        result.append(
            TimeSeriesPoint(
                label=key,
                prepared=round(b["prepared"], 2),
                sold=round(b["sold"], 2),
                leftover=round(b["leftover"], 2),
                discarded=round(b["discarded"], 2),
                revenue=rev if include_financials else None,
                prep_cost=pcost if include_financials else None,
                wastage_cost=round(b["wastage_cost"], 2) if include_financials else None,
                gross_contribution=round(rev - pcost, 2) if include_financials else None,
            )
        )
    return result


def get_overview(
    db: Session,
    *,
    is_admin: bool,
    target_date: Optional[date] = None,
    food_item_id: Optional[int] = None,
) -> OverviewResponse:
    ref_date = target_date or date.today()
    # If today has no records yet, still show today's zeros accurately while charts cover recent 30 days
    today_records = _filtered_records(db, date_from=ref_date, date_to=ref_date, food_item_id=food_item_id)
    today_prep = round(sum(float(r.quantity_prepared) for r in today_records), 2)
    today_sold = round(sum(float(r.quantity_sold) for r in today_records), 2)
    today_left = round(sum(float(r.edible_leftover) for r in today_records), 2)
    today_waste = round(sum(float(r.discarded_quantity) for r in today_records), 2)
    today_rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in today_records), 2)
    today_w_cost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in today_records), 2)

    recent_30 = _filtered_records(db, date_from=ref_date - timedelta(days=29), date_to=ref_date, food_item_id=food_item_id)
    item_source = today_records if today_records else recent_30
    items_ranked = sorted(_aggregate_items(item_source, include_financials=is_admin), key=lambda x: x.total_sold, reverse=True)
    best = (
        {"food_name": items_ranked[0].food_name, "quantity_sold": items_ranked[0].total_sold, "serving_unit": items_ranked[0].serving_unit}
        if items_ranked
        else None
    )
    lowest = (
        {"food_name": items_ranked[-1].food_name, "quantity_sold": items_ranked[-1].total_sold, "serving_unit": items_ranked[-1].serving_unit}
        if items_ranked
        else None
    )

    tomorrow = ref_date + timedelta(days=1)
    pred_q = db.query(func.coalesce(func.sum(PredictionRecord.predicted_demand), 0)).filter(PredictionRecord.target_date == tomorrow)
    rec_q = db.query(func.coalesce(func.sum(RecommendationRecord.recommended_quantity), 0)).filter(RecommendationRecord.target_date == tomorrow)
    if food_item_id:
        pred_q = pred_q.filter(PredictionRecord.food_item_id == food_item_id)
        rec_q = rec_q.filter(RecommendationRecord.food_item_id == food_item_id)
    tomorrow_pred = float(pred_q.scalar() or 0)
    tomorrow_rec = float(rec_q.scalar() or 0)

    daily_trend = _aggregate_series(recent_30, lambda d: d.isoformat(), include_financials=is_admin)
    year_records = _filtered_records(db, date_from=date(ref_date.year, 1, 1), date_to=ref_date, food_item_id=food_item_id)
    monthly_trend = _aggregate_series(year_records, lambda d: d.strftime("%Y-%m"), include_financials=is_admin)

    all_recent_items = sorted(_aggregate_items(recent_30, include_financials=is_admin), key=lambda x: x.total_sold, reverse=True)
    weekend = get_weekend_analytics(db, date_from=ref_date - timedelta(days=59), date_to=ref_date, food_item_id=food_item_id)

    return OverviewResponse(
        business_date=ref_date,
        today_prepared=today_prep,
        today_sold=today_sold,
        today_leftover=today_left,
        today_wastage=today_waste,
        today_revenue=today_rev if is_admin else None,
        today_wastage_cost=today_w_cost if is_admin else None,
        best_selling_item=best,
        lowest_selling_item=lowest,
        tomorrow_predicted_demand=round(tomorrow_pred, 2),
        tomorrow_recommended_prep=round(tomorrow_rec, 2),
        daily_trend=daily_trend,
        monthly_trend=monthly_trend,
        top_items=all_recent_items[:5],
        least_items=list(reversed(all_recent_items[-5:])) if all_recent_items else [],
        weekend_comparison=[w.model_dump() for w in weekend.items[:8]],
        financial_definitions=FINANCIAL_DEFINITIONS,
    )


def get_daily_analytics(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    food_item_id: Optional[int] = None,
    meal_period: Optional[str] = None,
) -> DailyAnalyticsResponse:
    records = _filtered_records(db, date_from=date_from, date_to=date_to, food_item_id=food_item_id, meal_period=meal_period)
    prep = round(sum(float(r.quantity_prepared) for r in records), 2)
    sold = round(sum(float(r.quantity_sold) for r in records), 2)
    left = round(sum(float(r.edible_leftover) for r in records), 2)
    disc = round(sum(float(r.discarded_quantity) for r in records), 2)
    rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in records), 2)
    pcost = round(sum(float(r.quantity_prepared * r.unit_cost) for r in records), 2)
    wcost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in records), 2)

    items = sorted(_aggregate_items(records, include_financials=True), key=lambda x: x.total_sold, reverse=True)
    series = _aggregate_series(records, lambda d: d.isoformat(), include_financials=True)

    return DailyAnalyticsResponse(
        date_from=date_from,
        date_to=date_to,
        total_prepared=prep,
        total_sold=sold,
        total_leftover=left,
        total_discarded=disc,
        sales_revenue=rev,
        prep_cost=pcost,
        wastage_cost=wcost,
        gross_contribution=round(rev - pcost, 2),
        best_selling_item=items[0] if items else None,
        lowest_selling_item=items[-1] if items else None,
        series=series,
        financial_definitions=FINANCIAL_DEFINITIONS,
    )


def get_monthly_analytics(db: Session, *, year: int, month: int, food_item_id: Optional[int] = None) -> MonthlyAnalyticsResponse:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) - timedelta(days=1) if month == 12 else date(year, month + 1, 1) - timedelta(days=1)
    records = _filtered_records(db, date_from=start, date_to=end, food_item_id=food_item_id)

    prep = round(sum(float(r.quantity_prepared) for r in records), 2)
    sold = round(sum(float(r.quantity_sold) for r in records), 2)
    left = round(sum(float(r.edible_leftover) for r in records), 2)
    disc = round(sum(float(r.discarded_quantity) for r in records), 2)
    rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in records), 2)
    pcost = round(sum(float(r.quantity_prepared * r.unit_cost) for r in records), 2)
    wcost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in records), 2)

    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    p_start = date(prev_year, prev_month, 1)
    p_end = start - timedelta(days=1)
    prev_records = _filtered_records(db, date_from=p_start, date_to=p_end, food_item_id=food_item_id)
    prev_comparison = None
    if prev_records:
        p_rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in prev_records), 2)
        p_sold = round(sum(float(r.quantity_sold) for r in prev_records), 2)
        p_waste = round(sum(float(r.discarded_quantity) for r in prev_records), 2)
        prev_comparison = {
            "previous_month": f"{prev_year}-{prev_month:02d}",
            "previous_revenue": p_rev,
            "previous_sold": p_sold,
            "previous_discarded": p_waste,
            "revenue_change_pct": round(((rev - p_rev) / p_rev) * 100, 2) if p_rev > 0 else None,
            "sold_change_pct": round(((sold - p_sold) / p_sold) * 100, 2) if p_sold > 0 else None,
        }

    items = sorted(_aggregate_items(records, include_financials=True), key=lambda x: x.total_sold, reverse=True)
    year_records = _filtered_records(db, date_from=date(year, 1, 1), date_to=date(year, 12, 31), food_item_id=food_item_id)
    yearly_series = _aggregate_series(year_records, lambda d: d.strftime("%Y-%m"), include_financials=True)

    return MonthlyAnalyticsResponse(
        year=year,
        month=month,
        total_prepared=prep,
        total_sold=sold,
        total_leftover=left,
        total_discarded=disc,
        sales_revenue=rev,
        prep_cost=pcost,
        wastage_cost=wcost,
        gross_contribution=round(rev - pcost, 2),
        prev_month_comparison=prev_comparison,
        top_items=items[:10],
        least_items=list(reversed(items[-10:])) if items else [],
        yearly_monthly_series=yearly_series,
    )


def get_yearly_analytics(db: Session, *, year: int, food_item_id: Optional[int] = None) -> YearlyAnalyticsResponse:
    records = _filtered_records(db, date_from=date(year, 1, 1), date_to=date(year, 12, 31), food_item_id=food_item_id)
    prep = round(sum(float(r.quantity_prepared) for r in records), 2)
    sold = round(sum(float(r.quantity_sold) for r in records), 2)
    disc = round(sum(float(r.discarded_quantity) for r in records), 2)
    rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in records), 2)
    pcost = round(sum(float(r.quantity_prepared * r.unit_cost) for r in records), 2)
    wcost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in records), 2)

    prev_records = _filtered_records(db, date_from=date(year - 1, 1, 1), date_to=date(year - 1, 12, 31), food_item_id=food_item_id)
    yoy = None
    if prev_records:
        prev_rev = round(sum(float(r.quantity_sold * r.unit_selling_price) for r in prev_records), 2)
        prev_sold = round(sum(float(r.quantity_sold) for r in prev_records), 2)
        prev_wcost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in prev_records), 2)
        yoy = {
            "previous_year": year - 1,
            "previous_revenue": prev_rev,
            "previous_sold": prev_sold,
            "previous_wastage_cost": prev_wcost,
            "revenue_change_pct": round(((rev - prev_rev) / prev_rev) * 100, 2) if prev_rev > 0 else None,
        }

    items = sorted(_aggregate_items(records, include_financials=True), key=lambda x: x.total_sold, reverse=True)
    monthly_series = _aggregate_series(records, lambda d: d.strftime("%Y-%m"), include_financials=True)

    return YearlyAnalyticsResponse(
        year=year,
        total_prepared=prep,
        total_sold=sold,
        total_discarded=disc,
        sales_revenue=rev,
        prep_cost=pcost,
        wastage_cost=wcost,
        gross_contribution=round(rev - pcost, 2),
        yoy_comparison=yoy,
        monthly_series=monthly_series,
        best_selling_items=items[:10],
    )


def get_weekend_analytics(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    food_item_id: Optional[int] = None,
) -> WeekendAnalyticsResponse:
    records = _filtered_records(db, date_from=date_from, date_to=date_to, food_item_id=food_item_id)

    item_buckets: dict[int, dict[str, Any]] = {}
    daily_totals_weekday: dict[date, float] = defaultdict(float)
    daily_totals_weekend: dict[date, float] = defaultdict(float)

    for r in records:
        dow = r.business_date.weekday()  # 0=Mon..4=Fri, 5=Sat, 6=Sun
        sold = float(r.quantity_sold)
        b = item_buckets.setdefault(
            r.food_item_id,
            {
                "food_item_id": r.food_item_id,
                "food_name": r.food_item.name if r.food_item else f"Item {r.food_item_id}",
                "meal_period": r.meal_period,
                "wd": [],
                "sat": [],
                "sun": [],
            },
        )
        if dow < 5:
            b["wd"].append(sold)
            daily_totals_weekday[r.business_date] += sold
        elif dow == 5:
            b["sat"].append(sold)
            daily_totals_weekend[r.business_date] += sold
        else:
            b["sun"].append(sold)
            daily_totals_weekend[r.business_date] += sold

    comparisons: list[WeekendItemComparison] = []
    for b in item_buckets.values():
        wd_avg = round(sum(b["wd"]) / len(b["wd"]), 2) if b["wd"] else 0.0
        sat_avg = round(sum(b["sat"]) / len(b["sat"]), 2) if b["sat"] else 0.0
        sun_avg = round(sum(b["sun"]) / len(b["sun"]), 2) if b["sun"] else 0.0
        we_vals = b["sat"] + b["sun"]
        we_avg = round(sum(we_vals) / len(we_vals), 2) if we_vals else 0.0
        pct = round(((we_avg - wd_avg) / wd_avg) * 100, 2) if wd_avg > 0 and we_vals else None

        if pct is None:
            summary = "Insufficient weekday or weekend records for comparison."
        elif pct >= 10:
            summary = f"Weekend demand increases by +{pct}% (avg {we_avg} vs {wd_avg} on weekdays)."
        elif pct <= -10:
            summary = f"Weekend demand decreases by {pct}% (avg {we_avg} vs {wd_avg} on weekdays)."
        else:
            summary = f"Demand stays steady between weekdays ({wd_avg}) and weekends ({we_avg})."

        comparisons.append(
            WeekendItemComparison(
                food_item_id=b["food_item_id"],
                food_name=b["food_name"],
                meal_period=b["meal_period"],
                weekday_avg=wd_avg,
                saturday_avg=sat_avg,
                sunday_avg=sun_avg,
                weekend_avg=we_avg,
                pct_change=pct,
                weekday_days=len(b["wd"]),
                weekend_days=len(we_vals),
                summary=summary,
            )
        )

    comparisons.sort(key=lambda x: abs(x.pct_change or 0.0), reverse=True)
    wd_total_avg = round(sum(daily_totals_weekday.values()) / len(daily_totals_weekday), 2) if daily_totals_weekday else 0.0
    we_total_avg = round(sum(daily_totals_weekend.values()) / len(daily_totals_weekend), 2) if daily_totals_weekend else 0.0
    overall_pct = round(((we_total_avg - wd_total_avg) / wd_total_avg) * 100, 2) if wd_total_avg > 0 and daily_totals_weekend else None

    return WeekendAnalyticsResponse(
        date_from=date_from,
        date_to=date_to,
        items=comparisons,
        overall_weekday_avg_total=wd_total_avg,
        overall_weekend_avg_total=we_total_avg,
        overall_pct_change=overall_pct,
    )


def get_wastage_analytics(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    food_item_id: Optional[int] = None,
    meal_period: Optional[str] = None,
) -> WastageAnalyticsResponse:
    records = _filtered_records(db, date_from=date_from, date_to=date_to, food_item_id=food_item_id, meal_period=meal_period)
    total_prep = round(sum(float(r.quantity_prepared) for r in records), 2)
    total_disc = round(sum(float(r.discarded_quantity) for r in records), 2)
    total_left = round(sum(float(r.edible_leftover) for r in records), 2)
    total_wcost = round(sum(float(r.discarded_quantity * r.unit_cost) for r in records), 2)
    overall_pct = round((total_disc / total_prep) * 100, 2) if total_prep > 0 else 0.0

    items = _aggregate_items(records, include_financials=True)
    highest = sorted(items, key=lambda x: (x.wastage_cost or 0.0, x.total_discarded), reverse=True)
    lowest = sorted(items, key=lambda x: (x.wastage_percentage, x.total_discarded))
    trend = _aggregate_series(records, lambda d: d.isoformat(), include_financials=True)

    # Data-supported actionable insights (only generated when backed by actual records)
    insights: list[str] = []
    by_item_wd_we: dict[tuple[str, str, bool], list[tuple[float, float]]] = defaultdict(list)
    for r in records:
        fname = r.food_item.name if r.food_item else f"Item {r.food_item_id}"
        is_we = r.business_date.weekday() >= 5
        prep = float(r.quantity_prepared)
        excess = float(r.discarded_quantity + r.edible_leftover)
        if prep > 0:
            by_item_wd_we[(fname, r.meal_period, is_we)].append((excess, prep))

    for (fname, mp, is_we), pairs in by_item_wd_we.items():
        if len(pairs) >= 3:
            avg_excess = sum(p[0] for p in pairs) / len(pairs)
            avg_prep = sum(p[1] for p in pairs) / len(pairs)
            excess_pct = (avg_excess / avg_prep) * 100 if avg_prep > 0 else 0.0
            if excess_pct >= 12.0 and avg_excess >= 2.0:
                day_label = "weekend" if is_we else "weekday"
                insights.append(
                    f"{fname} ({mp}) averages {avg_excess:.1f} leftover/discarded units ({excess_pct:.1f}% of prepared) on {day_label}s across {len(pairs)} recorded days. Consider reducing baseline preparation."
                )

    for it in highest[:3]:
        if it.wastage_percentage >= 10.0 and it.total_discarded > 0:
            insights.append(
                f"{it.food_name} ({it.meal_period}) recorded {it.wastage_percentage:.1f}% discarded wastage ({it.total_discarded:.1f} {it.serving_unit}, cost {(it.wastage_cost or 0):.2f})."
            )

    return WastageAnalyticsResponse(
        date_from=date_from,
        date_to=date_to,
        total_discarded=total_disc,
        total_edible_leftover=total_left,
        total_prepared=total_prep,
        overall_wastage_pct=overall_pct,
        total_wastage_cost=total_wcost,
        highest_wastage_items=highest[:10],
        lowest_wastage_items=lowest[:10],
        trend_series=trend,
        insights=insights[:8],
    )


def get_food_performance(
    db: Session,
    *,
    date_from: date,
    date_to: date,
    meal_period: Optional[str] = None,
) -> list[ItemMetric]:
    records = _filtered_records(db, date_from=date_from, date_to=date_to, meal_period=meal_period)
    return sorted(_aggregate_items(records, include_financials=True), key=lambda x: x.total_sold, reverse=True)

