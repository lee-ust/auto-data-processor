"""End-to-end smoke test on the bundled sample datasets.

Usage:
    .venv\\Scripts\\python.exe scripts\\smoke_test.py
    .venv\\Scripts\\python.exe scripts\\smoke_test.py --fallback   # force rules-only path

The real run uses whatever planner Ollama offers; --fallback skips the model so
you can verify the pipeline when Ollama is not running.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fallback", action="store_true", help="Force the transparent rules fallback.")
    args = parser.parse_args()
    if args.fallback:
        os.environ["OLLAMA_MODEL"] = "__lumen_force_fallback__"

    from app.service import build_sample_report
    from app.storage import delete_report

    failed = False
    for key in ("cardiology", "iris"):
        try:
            report = build_sample_report(key)
        except Exception as exc:  # pragma: no cover - command-line reporting helper
            print(f"[FAIL] {key}: {exc}")
            failed = True
            continue
        print(f"\n=== {report['report_title']}  ({report['id']}) ===")
        print(
            f"rows={report['dataset']['rows_analyzed']}  cols={report['dataset']['columns_analyzed']}  "
            f"planner={report['model']['name'] or 'rules fallback'}  source={report['model']['source']}  "
            f"latency_ms={report['model']['latency_ms']}"
        )
        print(
            f"tests={report['significance']['n_tests']}  significant={report['significance']['n_significant']}  "
            f"charts={len(report['charts'])}  pdf={report['pdf_available']}"
        )
        for t in report["tests"]:
            print(f"  {t['index']:02d}. {t['title']} — {t['test_label']} — {t['p_display']} / {t['q_display']} — {t['effect_display']}")
        if report.get("plan", {}).get("validation_notes"):
            print("  planner adjustments:", "; ".join(report["plan"]["validation_notes"]))
        if not report["pdf_available"]:
            print("  [FAIL] PDF missing")
            failed = True
        # Keep the data folder tidy during routine smoke tests.
        delete_report(report["id"])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
