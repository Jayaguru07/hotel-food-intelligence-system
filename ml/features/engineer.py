from typing import Tuple
import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "food_item_id",
    "meal_period_code",
    "day_of_week",
    "is_weekend",
    "day_of_month",
    "month",
    "week_of_year",
    "is_holiday",
    "selling_price",
    "cost_per_portion",
    "lag_1d_sold",
    "lag_7d_sold",
    "rolling_7d_mean",
    "rolling_14d_mean",
    "rolling_30d_mean",
    "rolling_7d_std",
    "item_historical_mean",
    "stockout_rate_14d",
]

MEAL_PERIOD_MAP = {
    "breakfast": 0,
    "lunch": 1,
    "dinner": 2,
    "snacks": 3,
    "all_day": 4,
}


def build_causal_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Engineer calendar, item, and strictly causal lag/rolling demand features.
    All lag/rolling calculations use .shift(1) after chronological sorting
    to prevent any future-data leakage.
    """
    if df.empty:
        return df.copy()

    work = df.copy()
    work["business_date"] = pd.to_datetime(work["business_date"])
    work = work.sort_values(["food_item_id", "meal_period", "business_date"]).reset_index(drop=True)

    work["meal_period_code"] = work["meal_period"].map(lambda m: MEAL_PERIOD_MAP.get(str(m).lower(), 4))
    work["day_of_week"] = work["business_date"].dt.dayofweek
    work["is_weekend"] = (work["day_of_week"] >= 5).astype(int)
    work["day_of_month"] = work["business_date"].dt.day
    work["month"] = work["business_date"].dt.month
    work["week_of_year"] = work["business_date"].dt.isocalendar().week.astype(int)
    work["is_holiday"] = work["is_holiday"].astype(int)

    grp = work.groupby(["food_item_id", "meal_period"], group_keys=False)

    # Strictly causal shifted series (only observations strictly prior to current row)
    shifted_sales = grp["quantity_sold"].shift(1)
    shifted_stockout = grp["is_stockout"].shift(1).astype(float)

    work["lag_1d_sold"] = shifted_sales
    work["lag_7d_sold"] = grp["quantity_sold"].shift(7)
    work["rolling_7d_mean"] = grp["quantity_sold"].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    work["rolling_14d_mean"] = grp["quantity_sold"].transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())
    work["rolling_30d_mean"] = grp["quantity_sold"].transform(lambda s: s.shift(1).rolling(30, min_periods=1).mean())
    work["rolling_7d_std"] = grp["quantity_sold"].transform(lambda s: s.shift(1).rolling(7, min_periods=2).std()).fillna(0.0)
    work["item_historical_mean"] = grp["quantity_sold"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    work["stockout_rate_14d"] = grp["is_stockout"].transform(
        lambda s: s.astype(float).shift(1).rolling(14, min_periods=1).mean()
    ).fillna(0.0)

    # Drop the very first observation per item where zero causal history exists,
    # and fill lag_7d_sold fallback with causal item_historical_mean (never future data)
    work = work[work["item_historical_mean"].notna()].copy()
    work["lag_1d_sold"] = work["lag_1d_sold"].fillna(work["item_historical_mean"])
    work["lag_7d_sold"] = work["lag_7d_sold"].fillna(work["rolling_7d_mean"])
    work["rolling_7d_mean"] = work["rolling_7d_mean"].fillna(work["item_historical_mean"])
    work["rolling_14d_mean"] = work["rolling_14d_mean"].fillna(work["rolling_7d_mean"])
    work["rolling_30d_mean"] = work["rolling_30d_mean"].fillna(work["rolling_14d_mean"])

    return work.sort_values(["business_date", "food_item_id"]).reset_index(drop=True)


def build_single_target_feature_row(
    history_df: pd.DataFrame,
    *,
    food_item_id: int,
    meal_period: str,
    target_date: pd.Timestamp,
    selling_price: float,
    cost_per_portion: float,
    is_holiday: bool = False,
) -> Tuple[dict, dict]:
    """
    Build one causal feature row for `target_date` using ONLY records with business_date < target_date.
    Returns (feature_dict, stats_dict).
    """
    eligible = history_df[
        (history_df["food_item_id"] == food_item_id)
        & (history_df["meal_period"] == meal_period)
        & (pd.to_datetime(history_df["business_date"]) < pd.Timestamp(target_date))
    ].sort_values("business_date")

    dow = int(pd.Timestamp(target_date).dayofweek)
    is_weekend = 1 if dow >= 5 else 0

    if eligible.empty:
        stats = {
            "history_count": 0,
            "historical_avg": 0.0,
            "comparable_weekday_avg": 0.0,
            "recent_7d_avg": 0.0,
            "stockout_rate_14d": 0.0,
            "weekday_avg": 0.0,
            "weekend_avg": 0.0,
        }
        feat = {
            "food_item_id": food_item_id,
            "meal_period_code": MEAL_PERIOD_MAP.get(meal_period.lower(), 4),
            "day_of_week": dow,
            "is_weekend": is_weekend,
            "day_of_month": int(pd.Timestamp(target_date).day),
            "month": int(pd.Timestamp(target_date).month),
            "week_of_year": int(pd.Timestamp(target_date).isocalendar().week),
            "is_holiday": int(is_holiday),
            "selling_price": float(selling_price),
            "cost_per_portion": float(cost_per_portion),
            "lag_1d_sold": 0.0,
            "lag_7d_sold": 0.0,
            "rolling_7d_mean": 0.0,
            "rolling_14d_mean": 0.0,
            "rolling_30d_mean": 0.0,
            "rolling_7d_std": 0.0,
            "item_historical_mean": 0.0,
            "stockout_rate_14d": 0.0,
        }
        return feat, stats

    sales = eligible["quantity_sold"].astype(float)
    dates = pd.to_datetime(eligible["business_date"])
    dows = dates.dt.dayofweek
    same_dow = sales[dows == dow]
    wd_sales = sales[dows < 5]
    we_sales = sales[dows >= 5]

    hist_mean = float(sales.mean())
    r7 = float(sales.tail(7).mean())
    r14 = float(sales.tail(14).mean())
    r30 = float(sales.tail(30).mean())
    r7_std = float(sales.tail(7).std(ddof=1)) if len(sales.tail(7)) >= 2 else 0.0
    lag_1d = float(sales.iloc[-1])
    lag_7d = float(same_dow.iloc[-1]) if not same_dow.empty else r7
    stockout_14d = float(eligible["is_stockout"].tail(14).astype(float).mean())

    stats = {
        "history_count": int(len(eligible)),
        "historical_avg": round(hist_mean, 2),
        "comparable_weekday_avg": round(float(same_dow.mean()), 2) if not same_dow.empty else round(hist_mean, 2),
        "recent_7d_avg": round(r7, 2),
        "stockout_rate_14d": round(stockout_14d, 4),
        "weekday_avg": round(float(wd_sales.mean()), 2) if not wd_sales.empty else round(hist_mean, 2),
        "weekend_avg": round(float(we_sales.mean()), 2) if not we_sales.empty else round(hist_mean, 2),
    }

    feat = {
        "food_item_id": food_item_id,
        "meal_period_code": MEAL_PERIOD_MAP.get(meal_period.lower(), 4),
        "day_of_week": dow,
        "is_weekend": is_weekend,
        "day_of_month": int(pd.Timestamp(target_date).day),
        "month": int(pd.Timestamp(target_date).month),
        "week_of_year": int(pd.Timestamp(target_date).isocalendar().week),
        "is_holiday": int(is_holiday),
        "selling_price": float(selling_price),
        "cost_per_portion": float(cost_per_portion),
        "lag_1d_sold": lag_1d,
        "lag_7d_sold": lag_7d,
        "rolling_7d_mean": r7,
        "rolling_14d_mean": r14,
        "rolling_30d_mean": r30,
        "rolling_7d_std": r7_std if not np.isnan(r7_std) else 0.0,
        "item_historical_mean": hist_mean,
        "stockout_rate_14d": stockout_14d,
    }
    return feat, stats

