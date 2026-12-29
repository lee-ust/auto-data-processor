"""Report generation orchestrator, including optional predictive modelling."""

from __future__ import annotations

import logging
import shutil
import tempfile
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .charts import render_charts
from .config import ALLOWED_EXTENSIONS, MAX_UPLOAD_BYTES, REPORTS_DIR
from .ingest import (
    DataError,
    apply_ai_cleaning,
    basic_clean,
    coerce_numeric_columns,
    profile_dataframe,
    read_table,
)
from .llm import plan_analysis, revalidate_plan
from .ml_engine import MLDataError, preview_dataset, train_ml_workflow
from .samples import read_sample
from .stats_engine import label_column, run_analysis
from .storage import load_report, new_report_id, report_dir, save_report


logger = logging.getLogger("lumen.service")


def _title_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    title = label_column(stem.replace("_", " ").replace("-", " ").strip())
    return title or "Data report"


def _validate_upload(data: bytes, filename: str) -> str:
    filename = Path(str(filename or "upload")).name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise DataError("Unsupported file type. Upload a .csv, .tsv, .xlsx, or .xls file.")
    if len(data) == 0:
        raise DataError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise DataError("The file is larger than the 50 MB upload limit.")
    return filename


def preview_from_bytes(data: bytes, filename: str, *, sheet: str | None = None) -> dict[str, Any]:
    """Return target options for a dataset using the same safe prep as a report."""
    filename = _validate_upload(data, filename)
    suffix = Path(filename).suffix.lower()
    # Use a workspace-local temporary file: the machine's TEMP directory can be locked.
    temp_dir = REPORTS_DIR.parent / ".preview"
    temp_dir.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(suffix=suffix, prefix="preview_", dir=str(temp_dir))
    import os

    os.close(fd)
    Path(temp_name).write_bytes(data)
    try:
        loaded = read_table(Path(temp_name), filename, sheet=sheet)
        actions: list[dict[str, Any]] = []
        df = coerce_numeric_columns(basic_clean(loaded.df, actions), actions)
        if df.empty or len(df.columns) == 0:
            raise DataError("No data remained after removing empty rows and columns.")
        # Curate a likely analysis table for target selection: only remove rows or
        # columns that are unambiguously structural (trailing totals, very sparse).
        df, _ = apply_ai_cleaning(df, {"drop_footer_rows": True, "drop_sparse_columns": True}, actions)
        if df.empty or len(df.columns) == 0:
            raise DataError("No data remained after preview cleaning.")
        options = preview_dataset(df)
        options.update(
            {
                "file_name": filename,
                "file_type": loaded.meta.get("file_type"),
                "sheet": loaded.meta.get("sheet"),
                "sheets": loaded.meta.get("sheets", []),
            }
        )
        return options
    finally:
        Path(temp_name).unlink(missing_ok=True)


def preview_sample(sample_key: str) -> dict[str, Any]:
    data, info = read_sample(sample_key)
    options = preview_from_bytes(data, info["file_name"], sheet=None)
    options["sample_key"] = sample_key
    options["suggested_positive_class"] = next(
        (
            c.get("suggested_positive_class")
            for c in options.get("columns", [])
            if c.get("name") == options.get("suggested_target")
        ),
        None,
    )
    return options


def _load_cleaned_for_report(report: dict[str, Any], directory: Path) -> tuple[Any, dict[str, Any]]:
    """Rebuild the exact cleaned table from the stored source and cleaning flags."""
    filename = str(report.get("file", {}).get("name") or "")
    suffix = Path(filename).suffix.lower()
    source_path = directory / f"source{suffix}"
    if not suffix or suffix not in ALLOWED_EXTENSIONS or not source_path.exists():
        raise DataError("The original uploaded file is no longer available for this report.")
    loaded = read_table(source_path, filename, sheet=report.get("file", {}).get("sheet"))
    actions: list[dict[str, Any]] = []
    df = coerce_numeric_columns(basic_clean(loaded.df, actions), actions)
    flags = report.get("plan", {}).get("cleaning_flags") or {}
    df, _ = apply_ai_cleaning(df, flags, actions)
    if df.empty or len(df.columns) == 0:
        raise DataError("The cleaned table for this report is empty.")
    expected_columns = {d["name"] for d in report.get("data_dictionary", [])}
    if expected_columns and not expected_columns.issubset(set(df.columns)):
        missing = sorted(expected_columns - set(df.columns))
        raise DataError(
            "Could not reconstruct the cleaned table for this report"
            + (f" (missing: {', '.join(missing[:4])})." if missing else ".")
        )
    return df, profile_dataframe(df, include_candidates=False)


def get_ml_options(report_id: str) -> dict[str, Any]:
    report = load_report(report_id)
    directory = report_dir(report_id)
    if report.get("ml_options"):
        return report["ml_options"]
    df, _ = _load_cleaned_for_report(report, directory)
    options = preview_dataset(df)
    options.update({"file_name": report.get("file", {}).get("name"), "file_type": report.get("file", {}).get("file_type"), "sheet": report.get("file", {}).get("sheet")})
    return options


def _remove_pdf_warnings(warnings_list: list[str]) -> list[str]:
    prefixes = (
        "The PDF could not be generated for this run.",
        "The standalone model report PDF could not be generated",
    )
    return [w for w in warnings_list if not str(w).startswith(prefixes)]


def _generate_report_pdfs(report: dict[str, Any], directory: Path) -> None:
    """Generate/refresh the main PDF and, when ML is present, the standalone model PDF."""
    report["warnings"] = _remove_pdf_warnings(list(report.get("warnings") or []))
    try:
        from .pdf_report import generate_pdf

        pdf_path = directory / "report.pdf"
        generate_pdf(report, directory, pdf_path)
        report["pdf_available"] = bool(pdf_path.exists() and pdf_path.stat().st_size > 1000)
        report["pdf_url"] = f"/api/reports/{report['id']}/pdf" if report["pdf_available"] else None
    except Exception:
        logger.exception("PDF generation failed for report %s", report.get("id"))
        (directory / "pdf_error.log").write_text(traceback.format_exc(), encoding="utf-8")
        report["pdf_available"] = False
        report["pdf_url"] = None
        report["warnings"].append(
            "The PDF could not be generated for this run. The web report is still available; check pdf_error.log in the report folder."
        )
    ml = report.get("ml")
    if ml:
        ml_path = directory / "model_report.pdf"
        try:
            from .ml_pdf import generate_model_pdf

            generate_model_pdf(report, directory, ml_path)
            ok = bool(ml_path.exists() and ml_path.stat().st_size > 1000)
        except Exception:
            logger.exception("Model report PDF generation failed for report %s", report.get("id"))
            (directory / "model_pdf_error.log").write_text(traceback.format_exc(), encoding="utf-8")
            ok = False
        ml["model_report_available"] = ok
        ml["model_report_url"] = f"/api/reports/{report['id']}/model-report.pdf" if ok else None
        if not ok:
            report["warnings"].append(
                "The standalone model performance PDF could not be generated; the model results are still available in the web report and main PDF."
            )


def _ml_config_from_form(
    ml_enabled: bool | str | None,
    ml_target: str | None,
    ml_task: str | None,
    ml_positive_class: str | None,
) -> dict[str, Any] | None:
    if not ml_enabled:
        return None
    target = str(ml_target or "").strip()
    if not target:
        raise MLDataError("Choose a target column to train a predictive model, or turn off the predictive model option.")
    task = str(ml_task or "auto").strip().lower()
    if task not in {"auto", "classification", "regression"}:
        raise MLDataError("The modelling task must be auto, classification, or regression.")
    positive = str(ml_positive_class or "").strip() or None
    return {"target": target, "task": task, "positive_class": positive}


def normalize_ml_config(
    *,
    ml_enabled: bool | str | None = False,
    ml_target: str | None = None,
    ml_task: str | None = "auto",
    ml_positive_class: str | None = None,
) -> dict[str, Any] | None:
    enabled = ml_enabled if isinstance(ml_enabled, bool) else str(ml_enabled).strip().lower() in {"1", "true", "yes", "on"}
    return _ml_config_from_form(enabled, ml_target, ml_task, ml_positive_class)


def build_report(
    data: bytes,
    filename: str,
    *,
    sheet: str | None = None,
    sample_key: str | None = None,
    ml_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run ingest → AI plan → statistics → optional ML → charts → PDFs."""
    filename = _validate_upload(data, filename)
    suffix = Path(filename).suffix.lower()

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

        # 1) Local model plans roles, cleaning flags, and statistical candidates.
        plan = plan_analysis(profile_before)
        if plan.get("source") == "rules":
            plan["analyses"] = []

        # 2) Model-approved, conservative extra cleaning.
        cleaning_flags = dict(plan.get("cleaning") or {})
        df, _ = apply_ai_cleaning(df, cleaning_flags, actions)
        if df.empty or len(df.columns) == 0:
            raise DataError("No data rows remained after cleaning.")
        profile = profile_dataframe(df, include_candidates=True)

        # 3) Re-validate the plan against the final cleaned table.
        plan = revalidate_plan(plan, profile)

        # 4) Deterministic statistical report.
        stats = run_analysis(
            df,
            profile,
            plan,
            raw_rows=loaded.meta["raw_rows"],
            raw_columns=loaded.meta["raw_columns"],
            cleaning_actions=actions,
            file_name=filename,
        )

        # 5) Statistical charts.
        generated = render_charts(df, stats["chart_specs"], charts_dir, correlations=stats["correlations"])
        chart_specs: list[dict[str, Any]] = []
        for spec in stats["chart_specs"]:
            file_name = generated.get(spec["id"])
            if not file_name:
                continue
            chart_specs.append(spec)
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

        # 6) Assemble the statistical report payload.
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

        report: dict[str, Any] = {
            "id": report_id,
            "created_at": started.isoformat(),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "report_title": _title_from_filename(filename),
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
            "ml": None,
            "ml_options": preview_dataset(df),
        }

        # 7) Optional predictive modelling, trained on the same cleaned table.
        if ml_config:
            target = str(ml_config.get("target") or "").strip()
            ml_result = train_ml_workflow(
                df,
                target,
                task_requested=str(ml_config.get("task") or "auto"),
                positive_class=ml_config.get("positive_class"),
                charts_dir=charts_dir,
                model_dir=directory / "models",
                report_id=report_id,
                profile=profile,
            )
            report["ml"] = ml_result
            report["generated_at"] = datetime.now(timezone.utc).isoformat()

        # 8) PDFs, persistence.
        _generate_report_pdfs(report, directory)
        save_report(report)
        return report
    except (DataError, MLDataError):
        shutil.rmtree(directory, ignore_errors=True)
        raise
    except Exception:
        logger.exception("Report generation failed for %s", filename)
        shutil.rmtree(directory, ignore_errors=True)
        raise


def build_sample_report(sample_key: str, ml_config: dict[str, Any] | None = None) -> dict[str, Any]:
    data, info = read_sample(sample_key)
    return build_report(data, info["file_name"], sheet=None, sample_key=sample_key, ml_config=ml_config)


def add_model_to_report(
    report_id: str,
    *,
    target: str,
    task: str = "auto",
    positive_class: str | None = None,
) -> dict[str, Any]:
    """Train/replace the predictive model on an existing report's cleaned data."""
    report = load_report(report_id)
    directory = report_dir(report_id)
    target = str(target or "").strip()
    if not target:
        raise MLDataError("Choose a target column to train a predictive model.")
    task = str(task or "auto").strip().lower()
    if task not in {"auto", "classification", "regression"}:
        raise MLDataError("The modelling task must be auto, classification, or regression.")
    df, ml_profile = _load_cleaned_for_report(report, directory)
    # Render ML charts into a staging folder so a failed retrain cannot damage an old model section.
    staging = directory / "charts_ml_staging"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)
    try:
        ml_result = train_ml_workflow(
            df,
            target,
            task_requested=task,
            positive_class=(str(positive_class).strip() or None) if positive_class is not None else None,
            charts_dir=staging,
            model_dir=directory / "models",
            report_id=report_id,
            profile=ml_profile,
        )
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    charts_dir = directory / "charts"
    for old in charts_dir.glob("ml_*.png"):
        old.unlink(missing_ok=True)
    for new in staging.glob("ml_*.png"):
        shutil.move(str(new), str(charts_dir / new.name))
    shutil.rmtree(staging, ignore_errors=True)

    report["ml"] = ml_result
    report["ml_options"] = preview_dataset(df)
    report["updated_at"] = datetime.now(timezone.utc).isoformat()
    report["generated_at"] = report["updated_at"]
    report["warnings"] = _remove_pdf_warnings(list(report.get("warnings") or []))
    _generate_report_pdfs(report, directory)
    save_report(report)
    return report


def delete_model_artifacts(report: dict[str, Any], directory: Path) -> None:
    """Reserved helper for future model removal; not used by the public API yet."""
    report["ml"] = None
    for p in (directory / "models").glob("*"):
        if p.is_file():
            p.unlink(missing_ok=True)
    for p in (directory / "charts").glob("ml_*.png"):
        p.unlink(missing_ok=True)
    (directory / "model_report.pdf").unlink(missing_ok=True)
