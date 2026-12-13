from pathlib import Path
from typing import Dict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.clip(np.asarray(y_pred, dtype=float), 0.0, None)
    errors = y_true - y_pred
    abs_err = np.abs(errors)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    total_actual = float(np.sum(np.abs(y_true)))
    wape = float((np.sum(abs_err) / total_actual) * 100.0) if total_actual > 1e-6 else 0.0
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape": round(wape, 4),
    }


def save_actual_vs_predicted_plot(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    model_name: str,
    output_path: Path,
) -> str:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    n = min(len(y_true), 120)
    idx = np.arange(n)
    ax.plot(idx, y_true[-n:], label="Actual Demand", linewidth=1.8, color="#0f172a")
    ax.plot(idx, np.clip(y_pred[-n:], 0, None), label=f"Predicted ({model_name})", linewidth=1.6, linestyle="--", color="#2563eb")
    ax.set_title(f"Chronological Test Evaluation — {model_name}")
    ax.set_xlabel("Chronological Observation Index (Holdout Window)")
    ax.set_ylabel("Quantity Demanded")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=130)
    plt.close(fig)
    return str(output_path)

