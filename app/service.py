"""Report generation orchestrator."""

from __future__ import annotations

import logging
import re
import shutil
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .charts import render_charts
from .config import MAX_UPLOAD_BYTES, REPORTS_DIR, SAMPLE_DIR
from .ingest import (
    DataError,
    apply_ai_cleaning,
    basic_clean,
    coerce_numeric_columns,
    profile_dataframe,
    read_table,
)
from .llm import plan_analysis, revalidate_plan
from .samples import read_sample
from .stats_engine import label_column, run_analysis
from .storage import new_report_id, report_dir, save_report


logger = logging.getLogger("lumen.service")


def _title_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    title = label_column(stem.replace("_", " ").replace("-", " ").strip())
    return title or "Data report"


def build_report(
    data: bytes,
    filename: str,
    *,
    sheet: str | None = None,
    sample_key: str | None = None,
) -> dict[str, Any]:
    """Run the full ingest → plan → statistics → charts → PDF pipeline."""
    filename = Path(str(filename or "upload")).name
    suffix = Path(filename).suffix.lower()
    if not suffix:
        raise DataError("The file needs an extension (.csv, .tsv, .xlsx, or .xls).")
    if len(data) == 0:
        raise DataError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise DataError("The file is larger than the 50 MB upload limit.")

    report_id = new_report_id()
    directory = report_dir(report_id)
    directory.mkdir(parents=True, exist_ok=False)
    source_path = directory / f"source{suffix}"
    charts_dir = directory / "charts"
    charts_dir.mkdir(exist_ok=True)
    source_path.write_bytes(data)

    started = datetime.now(timezone.utc)
    try:
        loaded = read_table(source_path, filename, sheet=sheet)
        load_warnings = list(loaded.warnings)
        actions: list[dict[str, Any]] = []
        df = basic_clean(loaded.df, actions)
        df = coerce_numeric_columns(df, actions)
        if df.empty or len(df.columns) == 0:
            raise DataError("No data remained after removing empty rows and columns.")
        if not actions:
            actions.append(
                {
                    "type": "clean",
                    "label": "No structural cleaning needed",
                    "count": 0,
                    "detail": "No empty rows, repeated headers, duplicate rows, or empty columns were found.",
                }
            )
        profile_before = profile_dataframe(df, include_candidates=True)

        # 1) The local model plans roles, cleaning flags, and candidate analyses.
        plan = plan_analysis(profile_before)
        # A rules-only plan is re-derived from the cleaned table below, so its
        # fallback analyses reflect the rows and columns actually analysed.
        if plan.get("source") == "rules":
            plan["analyses"] = []

        # 2) Model-approved, conservative extra cleaning.
        cleaning_flags = dict(plan.get("cleaning") or {})
        df, dropped_cols = apply_ai_cleaning(df, cleaning_flags, actions)
        if df.empty or len(df.columns) == 0:
            raise DataError("No data rows remained after cleaning.")
        profile = profile_dataframe(df, include_candidates=True)

        # 3) Re-validate the plan against the final, cleaned table.
        plan = revalidate_plan(plan, profile)

        # 4) Deterministic statistics and narrative.
        stats = run_analysis(
            df,
            profile,
            plan,
            raw_rows=loaded.meta["raw_rows"],
            raw_columns=loaded.meta["raw_columns"],
            cleaning_actions=actions,
            file_name=filename,
        )

        # 5) Charts.
        generated = render_charts(df, stats["chart_specs"], charts_dir, correlations=stats["correlations"])
        chart_specs: list[dict[str, Any]] = []
        for spec in stats["chart_specs"]:
            file_name = generated.get(spec["id"])
            if not file_name:
                continue
            chart_specs.append(spec)
        # Drop dangling chart references.
        for test in stats["tests"]:
            cid = test.get("chart_id")
            if cid and cid not in generated:
                test.pop("chart_id", None)
        for finding in stats["findings"]:
            test = next((t for t in stats["tests"] if t["id"] == finding["test_id"]), None)
            finding["chart_id"] = test.get("chart_id") if test else None
        charts = [
            {
                "id": spec["id"],
                "kind": spec["kind"],
                "title": spec["title"],
                "subtitle": spec["subtitle"],
                "caption": spec["caption"],
                "file": generated[spec["id"]],
                "url": f"/api/reports/{report_id}/charts/{generated[spec['id']]}",
                "test_id": spec.get("test_id"),
                "test_index": spec.get("test_index"),
            }
            for spec in chart_specs
        ]

        # 6) Assemble the report payload.
        plan_source = plan.get("source", "ollama")
        model_name = plan.get("model")
        model_info = {
            "name": model_name,
            "provider": "Ollama · local" if model_name else "Rules fallback",
            "is_local": True,
            "used_llm": plan_source in {"ollama", "ollama+fallback"},
            "source": plan_source,
            "latency_ms": plan.get("latency_ms"),
            "ready": bool(plan.get("ready")),
            "ollama_reachable": bool(plan.get("ollama_reachable")),
            "error": (str(plan.get("error"))[:400] if plan.get("error") else None),
            "fallback": plan_source != "ollama",
        }
        plan_public = {
            "focus": plan.get("focus"),
            # A free-form structural note from a 2B model is too easy to make
            # subtly wrong; the deterministic profile facts are shown instead.
            "planner_note": None,
            "source": plan_source,
            "supplemented": bool(plan.get("supplemented")),
            "validation_notes": list(plan.get("validation_notes") or []),
            "cleaning_flags": cleaning_flags,
            "analyses": [
                {
                    "kind": a.get("kind"),
                    "test": a.get("test"),
                    "columns": a.get("columns", []),
                    "group": a.get("group", ""),
                    "question": a.get("question", ""),
                    "rationale": a.get("rationale", ""),
                    "origin": a.get("origin", "ai"),
                }
                for a in plan.get("analyses", [])
            ],
            "column_roles": [
                {
                    "column": d["name"],
                    "label": d["label"],
                    "role": d["role"],
                    "role_label": d["role_label"],
                    "reason": d["role_reason"],
                    "source": d["role_source"],
                }
                for d in stats["data_dictionary"]
            ],
        }
        warnings = load_warnings + list(stats.get("warnings") or [])
        if plan_source != "ollama":
            if plan_source == "rules":
                warnings.append(
                    "The local model planner was not available; rule-based planning was used. See the model details and methodology notes."
                )
            elif plan_source == "ollama+fallback":
                warnings.append(
                    "The local model left some parts of the plan unfilled; transparent rule-based fallback analyses completed them."
                )
        if plan_source in {"ollama", "ollama+fallback"}:
            for note in plan.get("validation_notes") or []:
                warnings.append(f"Planner suggestion adjusted: {note}")

        created_at = started.isoformat()
        report_title = _title_from_filename(filename)
        report: dict[str, Any] = {
            "id": report_id,
            "created_at": created_at,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "report_title": report_title,
            "file": {
                "name": filename,
                "size_bytes": int(loaded.meta.get("size_bytes", len(data))),
                "file_type": loaded.meta.get("file_type"),
                "sheet": loaded.meta.get("sheet"),
                "sheets": loaded.meta.get("sheets", []),
                "encoding": loaded.meta.get("encoding"),
                "delimiter": loaded.meta.get("delimiter"),
                "truncated": bool(loaded.meta.get("truncated")),
            },
            "model": model_info,
            "plan": plan_public,
            "is_sample": bool(sample_key),
            "sample_key": sample_key,
            "dataset": stats["dataset"],
            "cleaning": stats["cleaning"],
            "data_dictionary": stats["data_dictionary"],
            "descriptives": stats["descriptives"],
            "tests": stats["tests"],
            "significance": stats["significance"],
            "findings": stats["findings"],
            "correlations": stats["correlations"],
            "charts": charts,
            "narrative": stats["narrative"],
            "warnings": warnings,
            "pdf_url": None,
            "pdf_available": False,
        }

        # 7) PDF.
        try:
            from .pdf_report import generate_pdf

            pdf_path = directory / "report.pdf"
            generate_pdf(report, directory, pdf_path)
            report["pdf_available"] = pdf_path.exists() and pdf_path.stat().st_size > 1000
            if report["pdf_available"]:
                report["pdf_url"] = f"/api/reports/{report_id}/pdf"
        except Exception:
            logger.exception("PDF generation failed for report %s", report_id)
            (directory / "pdf_error.log").write_text(traceback.format_exc(), encoding="utf-8")
            report["pdf_available"] = False
            report["pdf_url"] = None
            report["warnings"].append(
                "The PDF could not be generated for this run. The web report is still available; check pdf_error.log in the report folder."
            )

        save_report(report)
        return report
    except DataError:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    except Exception:
        logger.exception("Report generation failed for %s", filename)
        shutil.rmtree(directory, ignore_errors=True)
        raise


def build_sample_report(sample_key: str) -> dict[str, Any]:
    data, info = read_sample(sample_key)
    return build_report(data, info["file_name"], sheet=None, sample_key=sample_key)
