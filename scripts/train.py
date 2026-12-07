"""Regenerate the dataset and retrain every model from scratch.

    python scripts/train.py            rebuild data, train, write artifacts
    python scripts/train.py --keep     keep the existing data, just retrain

Writes artifacts/models.joblib and artifacts/metrics.json, which the app loads.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib                                                 # noqa: E402

from src.config import ARTIFACTS                              # noqa: E402
from src.data_gen import generate, load_tables                # noqa: E402
from src.features import build_features                       # noqa: E402
from src.models import train_all                              # noqa: E402


def main() -> None:
    keep = "--keep" in sys.argv
    tables = load_tables() if keep else generate()
    print("dataset")
    for name, df in tables.items():
        print(f"  {name:<16} {len(df):>6} rows")

    df = build_features(tables)
    print(f"\nfeatures           {df.shape[0]} students x {df.shape[1]} columns")

    bundle = train_all(df)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, ARTIFACTS / "models.joblib")
    m = bundle["metrics"]

    print("\nrisk classifiers")
    for rep in m["risk"].values():
        print(f"  {rep['name']:<24} acc {rep['cv_accuracy']:.3f}  "
              f"recall {rep['cv_recall']:.3f}  ROC-AUC {rep['cv_roc_auc']:.3f}")
    s = m["score"]
    print(f"\nscore regressor        R2 {s['test_r2']:.3f}  MAE {s['test_mae']:.2f}")
    p = m["personas"]
    print(f"personas               k={p['k']}  silhouette {p['silhouette']:.3f}")
    for i, name in p["names"].items():
        print(f"    {i}: {name}")
    print(f"\nwrote {ARTIFACTS / 'models.joblib'}")
    print(f"wrote {ARTIFACTS / 'metrics.json'}")
    assert json.loads((ARTIFACTS / "metrics.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
