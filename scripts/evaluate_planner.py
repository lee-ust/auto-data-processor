"""Evaluate the local planner on the bundled datasets.

Prints the planned role/column choices and the executed tests, including
validation notes. Useful after changing the prompt or swapping models.

    .venv\\Scripts\\python.exe scripts\\evaluate_planner.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import SAMPLE_DIR  # noqa: E402
from app.ingest import basic_clean, coerce_numeric_columns, profile_dataframe, read_table  # noqa: E402
from app.llm import plan_analysis  # noqa: E402
from app.samples import ensure_samples  # noqa: E402
from app.service import build_sample_report  # noqa: E402
from app.storage import delete_report  # noqa: E402


def main() -> int:
    ensure_samples()
    all_ok = True
    for key, filename in (("cardiology", "cardiology_pilot.csv"), ("iris", "iris_measurements.xlsx")):
        loaded = read_table(SAMPLE_DIR / filename, filename)
        actions: list[dict] = []
        df = coerce_numeric_columns(basic_clean(loaded.df, actions), actions)
        profile = profile_dataframe(df)
        plan = plan_analysis(profile)
        print(f"\n=== {key} ===")
        print(
            f"planner={plan.get('model')}  source={plan.get('source')}  "
            f"latency={plan.get('latency_ms')} ms  error={plan.get('error')}"
        )
        print("focus:", plan.get("focus"))
        print("cleaning:", json.dumps(plan.get("cleaning"), ensure_ascii=False))
        print("planner note:", plan.get("planner_note"))
        for i, a in enumerate(plan.get("analyses", []), 1):
            print(f"  plan {i}: {a['kind']} {a['test']} columns={a['columns']} group={a['group']!r} origin={a['origin']}")
            print("           ", a["question"])
            print("           ", a["rationale"])
        ai_count = sum(1 for a in plan.get("analyses", []) if a.get("origin") == "ai")
        fallback_count = sum(1 for a in plan.get("analyses", []) if a.get("origin") == "fallback")
        print(f"analyses: {ai_count} planned by the model, {fallback_count} completed by rules")
        if plan.get("validation_notes"):
            print("validation notes:", "; ".join(plan["validation_notes"]))
        if plan.get("source") not in {"ollama", "ollama+fallback"} or ai_count < 1:
            print("  [WARN] The local model did not contribute a usable analysis plan.")
            all_ok = False

        report = build_sample_report(key)
        ok_pdf = report["pdf_available"]
        print(
            f"report source={report['model']['source']}  rows={report['dataset']['rows_analyzed']}  "
            f"tests={len(report['tests'])}  findings={len(report['findings'])}  charts={len(report['charts'])}  pdf={ok_pdf}"
        )
        for t in report["tests"]:
            print(f"  test {t['index']:02d}: {t['title']} | {t['test_label']} | {t['p_display']} | {t['q_display']} | {t['effect_display']}")
        if not ok_pdf:
            all_ok = False
        delete_report(report["id"])
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
