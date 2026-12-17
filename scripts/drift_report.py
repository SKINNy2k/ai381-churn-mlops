"""Build an Evidently data drift report from the professor's two churn datasets.

Run from the repository root with requirements-mlops.txt installed:
    python scripts/drift_report.py
"""

from pathlib import Path

import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset

from src import schema

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data" / "churn_v1.csv"
CURRENT = ROOT / "data" / "churn_v2.csv"
OUTPUT = ROOT / "reports" / "drift_report.html"


def load_features(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    frame = schema.validate(frame)
    # Identifiers and labels are not model features and should not drive drift metrics.
    return frame[schema.FEATURES].copy()


def main() -> None:
    reference = load_features(REFERENCE)
    current = load_features(CURRENT)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    report = Report([DataDriftPreset()])
    result = report.run(reference_data=reference, current_data=current)
    result.save_html(str(OUTPUT))
    print(f"Saved drift report to {OUTPUT}")


if __name__ == "__main__":
    main()
