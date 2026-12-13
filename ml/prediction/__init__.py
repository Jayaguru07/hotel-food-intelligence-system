from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np
import pandas as pd

from ml.features.engineer import FEATURE_COLUMNS, build_single_target_feature_row


def load_model_bundle(artifact_path: str | Path) -> Optional[Dict[str, Any]]:
    path = Path(artifact_path)
    if not path.exists():
        return None
    return joblib.load(path)


def predict_item_demand(
    *,
    history_df: pd.DataFrame,
    food_item_id: int,
    food_name: str,
    meal_period: str,
    target_date: pd.Timestamp,
    selling_price: float,
    cost_per_portion: float,
    is_holiday: bool,
    min_days_for_hotel_ml: int,
    model_bundle: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Predict demand for one food item on `target_date` using ONLY records strictly prior to `target_date`.
    Applies transparent cold-start fallbacks when hotel-specific history is limited.
    """
    feat, stats = build_single_target_feature_row(
        history_df,
        food_item_id=food_item_id,
        meal_period=meal_period,
        target_date=target_date,
        selling_price=selling_price,
        cost_per_portion=cost_per_portion,
        is_holiday=is_holiday,
    )

    n_hist = stats["history_count"]
    dow_name = target_date.strftime("%A")
    is_weekend = feat["is_weekend"] == 1

    if n_hist == 0:
        return {
            "prediction_mode": "cold_start_fallback",
            "predicted_demand": 0.0,
            "prediction_lower": 0.0,
            "prediction_upper": 0.0,
            "historical_avg": 0.0,
            "comparable_weekday_avg": 0.0,
            "confidence_level": "Insufficient Data",
            "explanation": (
                f"No historical records exist for {food_name} ({meal_period}) prior to {target_date.strftime('%Y-%m-%d')}. "
                "Record daily operational data before relying on forecasts."
            ),
            "features_snapshot": feat,
        }

    # Cold-start statistical baseline when item has fewer days than configured threshold
    if n_hist < min_days_for_hotel_ml or model_bundle is None or model_bundle.get("data_source_type") == "public_bootstrap":
        # Weighted combination of comparable weekday avg and recent 7-day average
        comp_avg = stats["comparable_weekday_avg"]
        r7 = stats["recent_7d_avg"]
        baseline_pred = round(max(0.0, 0.6 * comp_avg + 0.4 * r7), 2)
        spread = max(2.0, round(feat["rolling_7d_std"] * 1.28, 2))
        mode = "ml_bootstrap_reference" if (model_bundle and model_bundle.get("data_source_type") == "public_bootstrap") else "cold_start_fallback"
        conf = "Insufficient Data" if n_hist < 7 else "Low"

        pattern_note = _build_pattern_explanation(food_name, dow_name, is_weekend, stats, is_holiday)
        prefix = (
            f"Limited hotel history ({n_hist} days < {min_days_for_hotel_ml} required for hotel ML). "
            f"Using historical baseline ({baseline_pred:.1f})"
        )
        if mode == "ml_bootstrap_reference":
            prefix += " alongside public reference model."
        return {
            "prediction_mode": mode,
            "predicted_demand": baseline_pred,
            "prediction_lower": round(max(0.0, baseline_pred - spread), 2),
            "prediction_upper": round(baseline_pred + spread, 2),
            "historical_avg": stats["historical_avg"],
            "comparable_weekday_avg": stats["comparable_weekday_avg"],
            "confidence_level": conf,
            "explanation": f"{prefix} {pattern_note}",
            "features_snapshot": feat,
        }

    # Hotel-specific ML inference
    model = model_bundle.get("model")
    if model is not None:
        X = np.array([[feat[col] for col in FEATURE_COLUMNS]], dtype=float)
        raw_pred = float(model.predict(X)[0])
    else:
        raw_pred = float(feat["lag_7d_sold"])

    pred = round(max(0.0, raw_pred), 2)
    q80 = float(model_bundle.get("residual_q80", max(3.0, feat["rolling_7d_std"] * 1.28)))
    lower = round(max(0.0, pred - q80), 2)
    upper = round(pred + q80, 2)

    wape = float(model_bundle.get("test_metrics", {}).get("wape", 25.0))
    if n_hist >= 28 and wape <= 20.0:
        conf = "High"
    elif n_hist >= min_days_for_hotel_ml and wape <= 35.0:
        conf = "Medium"
    else:
        conf = "Low"

    explanation = _build_pattern_explanation(food_name, dow_name, is_weekend, stats, is_holiday)
    if stats["stockout_rate_14d"] >= 0.2:
        explanation += f" Recent stockouts occurred on {stats['stockout_rate_14d']*100:.0f}% of the last 14 days, indicating potential censored upside."

    return {
        "prediction_mode": "ml_hotel",
        "predicted_demand": pred,
        "prediction_lower": lower,
        "prediction_upper": upper,
        "historical_avg": stats["historical_avg"],
        "comparable_weekday_avg": stats["comparable_weekday_avg"],
        "confidence_level": conf,
        "explanation": explanation,
        "features_snapshot": feat,
    }


def _build_pattern_explanation(food_name: str, dow_name: str, is_weekend: bool, stats: dict, is_holiday: bool) -> str:
    wd = stats["weekday_avg"]
    we = stats["weekend_avg"]
    hist = stats["historical_avg"]
    r7 = stats["recent_7d_avg"]
    comp = stats["comparable_weekday_avg"]

    parts = []
    if is_weekend and wd > 0 and we > wd * 1.10:
        pct = ((we - wd) / wd) * 100
        parts.append(
            f"{food_name} demand is predicted higher on {dow_name} because historical weekend sales average {we:.1f} vs {wd:.1f} on weekdays (+{pct:.0f}%)."
        )
    elif not is_weekend and we > 0 and wd < we * 0.90:
        parts.append(
            f"{food_name} typically sees lower {dow_name} weekday volume (avg {wd:.1f}) compared to weekends ({we:.1f})."
        )
    else:
        parts.append(
            f"{food_name} on {dow_name} aligns with its comparable weekday average ({comp:.1f}) and recent 7-day trend ({r7:.1f} vs overall avg {hist:.1f})."
        )

    if is_holiday:
        parts.append("Configured hotel holiday indicator is active for this date.")
    return " ".join(parts)

