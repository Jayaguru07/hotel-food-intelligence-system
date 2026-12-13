from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from ml.evaluation.evaluate import compute_regression_metrics, save_actual_vs_predicted_plot
from ml.features.engineer import FEATURE_COLUMNS, build_causal_features
from ml.preprocessing.pipeline import load_public_food_demand_dataset


def chronological_split(df: pd.DataFrame, train_frac: float = 0.70, val_frac: float = 0.15):
    """
    Split dataset strictly chronologically by business_date (never random shuffle).
    """
    ordered = df.sort_values(["business_date", "food_item_id"]).reset_index(drop=True)
    n = len(ordered)
    if n < 30:
        raise ValueError(f"Insufficient feature rows ({n}) for chronological train/val/test evaluation (need >= 30).")

    train_end = int(n * train_frac)
    val_end = int(n * (train_frac + val_frac))
    train_end = max(train_end, 15)
    val_end = max(val_end, train_end + 5)
    if val_end >= n:
        val_end = n - 5

    return ordered.iloc[:train_end].copy(), ordered.iloc[train_end:val_end].copy(), ordered.iloc[val_end:].copy()


def _seasonal_baseline_predict(df: pd.DataFrame) -> np.ndarray:
    return df["lag_7d_sold"].fillna(df["rolling_7d_mean"]).fillna(df["item_historical_mean"]).to_numpy(dtype=float)


def train_and_evaluate(
    raw_df: pd.DataFrame,
    *,
    data_source_type: str,
    dataset_name: str,
    models_dir: Path,
    reports_dir: Path,
    version_tag: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build causal features, perform chronological train/val/test split, compare
    SeasonalBaseline against Linear, RandomForest, GradientBoosting, and XGBoost,
    evaluate on test set, and serialize the winning model artifact via joblib.
    """
    feat_df = build_causal_features(raw_df)
    train_df, val_df, test_df = chronological_split(feat_df)

    X_train = train_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_train = train_df["quantity_sold"].to_numpy(dtype=float)
    X_val = val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_val = val_df["quantity_sold"].to_numpy(dtype=float)
    X_test = test_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_test = test_df["quantity_sold"].to_numpy(dtype=float)

    candidates = {
        "LinearRegression": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=1.0))]),
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=120, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=-1
        ),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=140, max_depth=5, learning_rate=0.06, random_state=42
        ),
        "XGBoostRegressor": XGBRegressor(
            n_estimators=160,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            random_state=42,
            n_jobs=-1,
        ),
    }

    comparison: List[Dict[str, Any]] = []

    # 1. Baseline evaluation
    base_val_pred = _seasonal_baseline_predict(val_df)
    base_test_pred = _seasonal_baseline_predict(test_df)
    base_val_metrics = compute_regression_metrics(y_val, base_val_pred)
    base_test_metrics = compute_regression_metrics(y_test, base_test_pred)
    comparison.append(
        {
            "model_name": "SeasonalBaseline",
            "val_metrics": base_val_metrics,
            "test_metrics": base_test_metrics,
        }
    )

    best_name = "SeasonalBaseline"
    best_model = None
    best_val_mae = base_val_metrics["mae"]
    best_test_metrics = base_test_metrics
    best_val_residuals = np.abs(y_val - base_val_pred)
    best_test_pred = base_test_pred

    for name, est in candidates.items():
        est.fit(X_train, y_train)
        val_pred = np.clip(est.predict(X_val), 0.0, None)
        test_pred = np.clip(est.predict(X_test), 0.0, None)
        v_metrics = compute_regression_metrics(y_val, val_pred)
        t_metrics = compute_regression_metrics(y_test, test_pred)
        comparison.append(
            {
                "model_name": name,
                "val_metrics": v_metrics,
                "test_metrics": t_metrics,
            }
        )
        # Select strictly by chronological validation MAE
        if v_metrics["mae"] < best_val_mae:
            best_val_mae = v_metrics["mae"]
            best_name = name
            best_model = est
            best_test_metrics = t_metrics
            best_val_residuals = np.abs(y_val - val_pred)
            best_test_pred = test_pred

    # Empirical 80th percentile validation residual for calibrated uncertainty intervals
    residual_q80 = float(np.quantile(best_val_residuals, 0.80)) if len(best_val_residuals) > 0 else 5.0

    # Refit the selected ML estimator on train+val before final production serialization
    if best_model is not None:
        train_val_df = pd.concat([train_df, val_df], ignore_index=True)
        best_model.fit(
            train_val_df[FEATURE_COLUMNS].to_numpy(dtype=float),
            train_val_df["quantity_sold"].to_numpy(dtype=float),
        )

    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    version = version_tag or f"v{ts}-{data_source_type[:6]}"

    models_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = models_dir / f"demand_model_{version}.joblib"
    plot_path = reports_dir / f"eval_{version}.png"
    save_actual_vs_predicted_plot(y_test, best_test_pred, best_name, plot_path)

    bundle = {
        "model": best_model,
        "model_name": best_name,
        "version": version,
        "data_source_type": data_source_type,
        "training_dataset": dataset_name,
        "feature_columns": FEATURE_COLUMNS,
        "residual_q80": round(residual_q80, 4),
        "test_metrics": best_test_metrics,
        "baseline_test_metrics": base_test_metrics,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, artifact_path)

    return {
        "model_name": best_name,
        "version": version,
        "data_source_type": data_source_type,
        "training_dataset": dataset_name,
        "training_rows": int(len(feat_df)),
        "feature_columns": FEATURE_COLUMNS,
        "metrics": best_test_metrics,
        "baseline_metrics": base_test_metrics,
        "beats_baseline": best_test_metrics["mae"] <= base_test_metrics["mae"],
        "residual_q80": round(residual_q80, 4),
        "candidate_comparison": comparison,
        "artifact_path": str(artifact_path),
        "evaluation_plot_path": str(plot_path),
    }


def run_public_bootstrap_training(project_root: Path) -> Dict[str, Any]:
    raw_dir = project_root / "ml" / "datasets" / "raw"
    models_dir = project_root / "ml" / "saved_models"
    reports_dir = project_root / "ml" / "reports"
    df = load_public_food_demand_dataset(raw_dir)
    return train_and_evaluate(
        df,
        data_source_type="public_bootstrap",
        dataset_name="Genpact/Analytics Vidhya Food Demand Forecasting (food_demand_train.csv + meal_info.csv)",
        models_dir=models_dir,
        reports_dir=reports_dir,
        version_tag="v1.0.0-public",
    )

