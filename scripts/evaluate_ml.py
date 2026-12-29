"""End-to-end evaluation of the optional ML workflow on the bundled data.

Uses the local model when available; otherwise the ML planner falls back to
rules. The generated report folders are removed afterwards.

    .venv\\Scripts\\python.exe scripts\\evaluate_ml.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.service import (  # noqa: E402
    build_sample_report,
    get_model_inputs,
    predict_with_model,
)
from app.storage import delete_report, report_dir  # noqa: E402


JOBS = [
    ("iris", "species", "auto"),
    ("cardiology", "systolic_bp", "auto"),
]


def main() -> int:
    failed = False
    for key, target, task in JOBS:
        started = time.perf_counter()
        report = None
        try:
            report = build_sample_report(
                key, ml_config={"target": target, "task": task, "positive_class": None}
            )
        except Exception as exc:  # command-line reporting helper
            print(f"[FAIL] {key} → {target}: {exc}")
            failed = True
            continue
        try:
            ml = report.get("ml") or {}
            best = ml.get("best_model") or {}
            cards = ml.get("metrics_cards") or []
            print(f"\n=== {key} → {target} ({ml.get('task')}) ===")
            print(
                f"seconds={time.perf_counter() - started:.1f}  report={report['id']}  "
                f"task_source={ml.get('task_source')}  models_source={ml.get('models_source')}  "
                f"planner={ml.get('planner', {}).get('name') or 'rules'}  ml_plan_ms={ml.get('planner', {}).get('latency_ms')}"
            )
            print("models compared:", ", ".join(r.get("name", "?") for r in ml.get("leaderboard") or []))
            print(
                "winner:", best.get("name"),
                "| cv:", best.get("cv_mean"), "±", best.get("cv_std"),
                "| test:", (best.get("test_metrics") or {}),
            )
            print("cards:", [(c.get("label"), c.get("value"), c.get("format")) for c in cards])
            print("charts:", [c.get("kind") for c in ml.get("charts") or []])
            print(
                "warnings:", ml.get("warnings"),
                "| pdf:", report.get("pdf_available"),
                "| model_report:", ml.get("model_report_available"),
                "| model_file_bytes:", (ml.get("model_file") or {}).get("size_bytes"),
            )
            try_inputs = get_model_inputs(report["id"])
            try_values = {field["name"]: field.get("default") for field in try_inputs.get("features") or []}
            try_prediction = predict_with_model(report["id"], try_values)
            print(
                "try:", try_inputs.get("task"),
                "| prediction:", try_prediction.get("prediction"),
                "| predicted_probability:", try_prediction.get("predicted_probability"),
                "| warnings:", try_prediction.get("warnings"),
            )
            if try_prediction.get("prediction") is None:
                failed = True
            if not report.get("pdf_available") or not ml.get("model_report_available"):
                failed = True
        finally:
            delete_report(report["id"])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
