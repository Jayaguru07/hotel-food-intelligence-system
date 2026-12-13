from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ml.training.train import run_public_bootstrap_training


def main():
    res = run_public_bootstrap_training(ROOT_DIR)
    print("Public Bootstrap Training Complete:")
    print(f"  Selected Model : {res['model_name']} ({res['version']})")
    print(f"  Training Rows  : {res['training_rows']}")
    print(f"  Test Metrics   : {res['metrics']}")
    print(f"  Baseline MAE   : {res['baseline_metrics']['mae']} (beats baseline: {res['beats_baseline']})")
    print(f"  Artifact       : {res['artifact_path']}")
    print(f"  Eval Plot      : {res['evaluation_plot_path']}")
    print("  Candidate Comparison:")
    for c in res["candidate_comparison"]:
        print(f"    - {c['model_name']}: Test MAE={c['test_metrics']['mae']}, RMSE={c['test_metrics']['rmse']}, WAPE={c['test_metrics']['wape']}%")


if __name__ == "__main__":
    main()

