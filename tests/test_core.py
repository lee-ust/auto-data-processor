"""Core regression tests for cleaning, planning, statistics, and PDF output."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.multitest import multipletests

from app import service
from app.charts import render_charts
from app.config import SAMPLE_DIR
from app.ingest import (
    apply_ai_cleaning,
    basic_clean,
    coerce_numeric_columns,
    profile_dataframe,
    read_table,
)
from app.llm import normalize_plan
from app.samples import ensure_samples
from app.stats_engine import run_analysis
from app.storage import delete_report, list_reports, load_report


def _synthetic_frame() -> pd.DataFrame:
    rng = np.random.default_rng(123)
    n = 72
    treatment = np.array(["Drug"] * (n // 2) + ["Placebo"] * (n // 2))
    site = rng.choice(["North", "South", "West"], n)
    age = rng.integers(35, 75, n)
    systolic = 138 + 0.15 * (age - 55) - 11.5 * (treatment == "Drug") + rng.normal(0, 8, n)
    bmi = 25 + 2.1 * (rng.random(n) < 0.5) + rng.normal(0, 2.5, n)
    p_event = np.where(treatment == "Drug", 0.08, 0.30)
    adverse = np.where(rng.random(n) < p_event, "Yes", "No")
    return pd.DataFrame(
        {
            "Treatment": treatment,
            "Site": site,
            "Age": age,
            "Systolic BP": np.round(systolic, 1),
            "BMI": np.round(bmi, 1),
            "Adverse event": adverse,
        }
    )


def _raw_plan() -> dict:
    return {
        "focus": "Compare blood pressure by treatment and check associations.",
        "planner_note": "A balanced two-arm table with cardiometabolic measures.",
        "column_roles": [
            {"column": "Systolic BP", "role": "outcome", "reason": "Primary blood-pressure measure."},
            {"column": "Treatment", "role": "group", "reason": "Two treatment arms."},
            {"column": "Adverse event", "role": "group", "reason": "Binary safety outcome."},
            {"column": "Age", "role": "covariate", "reason": "Baseline characteristic."},
        ],
        "cleaning": {"drop_footer_rows": False, "drop_sparse_columns": False},
        "analyses": [
            {
                "kind": "group",
                "test": "welch_t",
                "columns": ["Systolic BP"],
                "group": "Treatment",
                "question": "Does systolic blood pressure differ by treatment?",
                "rationale": "Two independent groups and a continuous outcome.",
            },
            {
                "kind": "group",
                "test": "anova",
                "columns": ["Age"],
                "group": "Site",
                "question": "Does age differ by site?",
                "rationale": "Three sites; a one-way comparison.",
            },
            {
                "kind": "association",
                "test": "chi_square",
                "columns": ["Treatment", "Adverse event"],
                "group": "",
                "question": "Is treatment associated with adverse events?",
                "rationale": "Two binary categorical variables.",
            },
            {
                "kind": "correlation",
                "test": "pearson",
                "columns": ["Age", "BMI"],
                "group": "",
                "question": "Are age and BMI linearly related?",
                "rationale": "Two continuous measures.",
            },
        ],
    }


def test_sample_cleaning_removes_duplicates_footer_and_sparse_column():
    ensure_samples()
    loaded = read_table(SAMPLE_DIR / "cardiology_pilot.csv", "cardiology_pilot.csv")
    actions: list[dict] = []
    df = basic_clean(loaded.df, actions)
    df = coerce_numeric_columns(df, actions)
    assert len(df) == 181  # 180 patients + 2 duplicates + 1 trailing summary row - 2 duplicates
    profile = profile_dataframe(df)
    assert profile["suspected_footer_rows"] == 1
    assert any(c["name"] == "notes" and c["sparse"] for c in profile["columns"])

    df, dropped = apply_ai_cleaning(
        df, {"drop_footer_rows": True, "drop_sparse_columns": True}, actions
    )
    assert len(df) == 180
    assert dropped == ["notes"]
    assert "notes" not in df.columns
    assert not (df["patient_id"].astype(str) == "OVERALL").any()
    assert df["treatment"].value_counts().to_dict() == {"Drug": 90, "Placebo": 90}


def test_plan_validation_runs_tests_applies_fdr_and_builds_outputs():
    df = _synthetic_frame()
    profile = profile_dataframe(df)
    plan = normalize_plan(_raw_plan(), profile, source="ollama")
    assert plan["source"] == "ollama"
    assert len(plan["analyses"]) == 4
    assert plan["roles"]["Systolic BP"]["role"] == "outcome"

    result = run_analysis(
        df,
        profile,
        plan,
        raw_rows=len(df),
        raw_columns=len(df.columns),
        cleaning_actions=[],
        file_name="synthetic.csv",
        alpha=0.05,
    )
    tests = result["tests"]
    assert len(tests) == 4
    assert [t["kind"] for t in tests] == ["group", "group", "association", "correlation"]
    assert all(t["p_value"] is not None and 0 <= t["p_value"] <= 1 for t in tests)
    assert all(t["statistic_display"] and t["effect_display"] for t in tests)
    # FDR correction matches an independent implementation.
    expected_q = multipletests([t["p_value"] for t in tests], method="fdr_bh")[1]
    assert np.allclose([t["q_value"] for t in tests], expected_q, atol=1e-12)
    # Welch's t-test matches SciPy on the same complete cases.
    sub = df[["Systolic BP", "Treatment"]].dropna()
    a = sub.loc[sub["Treatment"] == "Drug", "Systolic BP"].to_numpy()
    b = sub.loc[sub["Treatment"] == "Placebo", "Systolic BP"].to_numpy()
    assert tests[0]["p_value"] == pytest.approx(stats.ttest_ind(a, b, equal_var=False).pvalue)
    assert tests[0]["test"] == "welch_t"
    assert tests[1]["test"] == "anova" and tests[1]["df"][0] == 2
    assert tests[2]["test"] in {"chi_square", "fisher_exact"}
    assert tests[3]["test"] == "pearson" and tests[3]["df"] == len(df) - 2
    for t in tests:
        assert t["assumptions"] and t["summary"].endswith(").")
    # Every successful test is listed in findings if and only if it passed FDR.
    assert len(result["findings"]) == sum(1 for t in tests if t["significant"])
    assert set(result["significance"]) >= {"alpha", "n_tests", "n_significant", "correction"}
    # Chart plan includes a box plot, scatter, association chart, distributions and heatmap kinds.
    kinds = {s["kind"] for s in result["chart_specs"]}
    assert {"box", "scatter", "association", "distributions", "heatmap"} <= kinds
    # Results must be JSON-serialisable (no NumPy scalars or arrays).
    import json

    json.dumps(result)


def test_invalid_model_suggestions_are_dropped_or_repaired():
    df = _synthetic_frame()
    profile = profile_dataframe(df)
    raw = _raw_plan()
    # Wrong test for a 3-level group: repaired to ANOVA.
    raw["analyses"][1]["test"] = "welch_t"
    # Unknown column: dropped.
    raw["analyses"].append(
        {
            "kind": "correlation",
            "test": "pearson",
            "columns": ["Age", "Not a real column"],
            "group": "",
            "question": "",
            "rationale": "",
        }
    )
    # Numeric column as a categorical association: dropped.
    raw["analyses"].append(
        {
            "kind": "association",
            "test": "chi_square",
            "columns": ["Age", "Treatment"],
            "group": "",
            "question": "",
            "rationale": "",
        }
    )
    plan = normalize_plan(raw, profile, source="ollama")
    assert len(plan["analyses"]) == 4
    assert plan["analyses"][1]["test"] == "anova"
    assert plan["validation_notes"]
    assert plan["source"] == "ollama"
    # A column marked identifier cannot be used as an analysis outcome.
    raw2 = _raw_plan()
    raw2["column_roles"].append({"column": "Age", "role": "identifier", "reason": "Test override."})
    raw2["analyses"] = [
        raw2["analyses"][3],
        raw2["analyses"][0],
    ]
    raw2["analyses"][0]["columns"] = ["Age", "BMI"]
    plan2 = normalize_plan(raw2, profile, source="ollama")
    assert plan2["roles"]["Age"]["role"] == "identifier"
    assert len(plan2["analyses"]) == 1  # the correlation referencing Age is dropped
    assert plan2["analyses"][0]["kind"] == "group"


def test_rules_fallback_plan_has_valid_structure():
    df = _synthetic_frame()
    profile = profile_dataframe(df)
    plan = normalize_plan({}, profile, source="rules")
    assert plan["source"] == "rules"
    assert plan["analyses"] and len(plan["analyses"]) <= 6
    assert all(a["origin"] == "fallback" for a in plan["analyses"])
    assert set(plan["cleaning"]) == {"drop_footer_rows", "drop_sparse_columns"}


def test_fixed_slot_plan_selects_candidates_and_fills_gaps():
    """The production planner schema selects candidate IDs into fixed slots."""
    df = _synthetic_frame()
    profile = profile_dataframe(df)
    candidates = profile["candidate_analyses"]
    primary = next(c for c in candidates if c["kind"] == "group" and c["group"] == "Treatment")
    duplicate_group = next(
        c for c in candidates
        if c["kind"] == "group" and c["group"] == "Treatment" and c["id"] != primary["id"]
    )
    association = next(c for c in candidates if c["kind"] == "association")
    correlations = [c for c in candidates if c["kind"] == "correlation"]
    raw = {
        "focus": "Compare the primary outcome across treatment and a second factor.",
        "planner_note": "",
        "column_roles": [
            {"column": primary["outcome"], "role": "outcome", "reason": "Primary measure."},
            {"column": "Treatment", "role": "group", "reason": "Main factor."},
        ],
        "cleaning": {"drop_footer_rows": False, "drop_sparse_columns": False},
        "primary_group": {
            "candidate_id": primary["id"],
            "test": "welch_t",
            "rationale": "Main outcome by treatment.",
        },
        "secondary_group": {
            "candidate_id": duplicate_group["id"],
            "test": "welch_t",
            "rationale": "This repeats the primary grouping column on purpose.",
        },
        "association": {"candidate_id": association["id"], "rationale": "Association candidate."},
        "correlations": [
            {
                "candidate_id": correlations[0]["id"],
                "test": "pearson",
                "rationale": "First correlation.",
            }
        ],
    }
    plan = normalize_plan(raw, profile, source="ollama")
    groups = [a for a in plan["analyses"] if a["kind"] == "group"]
    assert len(groups) <= 2
    assert len({a["group"] for a in groups}) == len(groups)  # never two comparisons per factor
    assert groups[0]["columns"] == [primary["outcome"]]
    assert any(a["kind"] == "association" and a["origin"] == "ai" for a in plan["analyses"])
    assert any(a["kind"] == "correlation" and a["origin"] == "ai" for a in plan["analyses"])
    # The duplicated grouping column was skipped and a distinct second factor was supplied by rules.
    assert len(groups) == 2
    assert any(a["origin"] == "fallback" for a in plan["analyses"])
    assert plan["source"] == "ollama+fallback"


def test_end_to_end_sample_report_with_pdf(monkeypatch):
    """Run the orchestrator without needing a live LLM, then inspect the PDF."""
    from pypdf import PdfReader

    def fake_plan(profile):
        plan = normalize_plan({}, profile, source="rules")
        plan.update(
            {
                "model": None,
                "ready": False,
                "ollama_reachable": True,
                "latency_ms": 1,
                "error": "Test double",
                "available_models": [],
            }
        )
        plan["source"] = "rules"
        return plan

    monkeypatch.setattr(service, "plan_analysis", fake_plan)
    report = service.build_sample_report("cardiology")
    try:
        assert report["dataset"]["rows_analyzed"] == 180
        assert report["dataset"]["columns_analyzed"] == 14
        assert report["file"]["file_type"] == "csv"
        assert report["pdf_available"] is True
        assert report["model"]["source"] == "rules"
        pdf_path = SAMPLE_DIR.parent / "data" / "reports" / report["id"] / "report.pdf"
        assert pdf_path.exists() and pdf_path.stat().st_size > 50_000
        reader = PdfReader(str(pdf_path))
        assert len(reader.pages) >= 7
        text = "\n".join((p.extract_text() or "") for p in reader.pages[:3])
        assert "Executive summary" in text
        assert report["report_title"] in text
        reloaded = load_report(report["id"])
        assert reloaded["id"] == report["id"]
        assert reloaded["tests"]
    finally:
        delete_report(report["id"])


def test_iris_workbook_roundtrip_and_analysis(monkeypatch):
    ensure_samples()
    loaded = read_table(SAMPLE_DIR / "iris_measurements.xlsx", "iris_measurements.xlsx")
    assert loaded.meta["sheet"] == "Iris measurements"
    actions: list[dict] = []
    df = coerce_numeric_columns(basic_clean(loaded.df, actions), actions)
    assert len(df) == 120
    profile = profile_dataframe(df)
    kinds = profile["kinds"]
    assert kinds["species"] == "categorical"
    assert kinds["petal_length_cm"] == "numeric"
    assert kinds["measurement_date"] == "datetime"
    assert kinds["measured_by"] == "categorical"

    def fake_plan(profile):
        plan = normalize_plan({}, profile, source="rules")
        plan.update(
            {
                "model": None,
                "ready": False,
                "ollama_reachable": True,
                "latency_ms": 1,
                "error": None,
                "available_models": [],
            }
        )
        plan["source"] = "rules"
        return plan

    monkeypatch.setattr(service, "plan_analysis", fake_plan)
    report = service.build_sample_report("iris")
    try:
        assert report["dataset"]["rows_analyzed"] == 120
        assert report["pdf_available"] is True
        assert any(t["kind"] == "group" for t in report["tests"])
        assert any(t["kind"] == "correlation" for t in report["tests"])
        assert any(c["kind"] == "heatmap" for c in report["charts"])
        assert any(d["column"] == "measurement_date" for d in report["descriptives"]["datetime"])
    finally:
        delete_report(report["id"])


def test_text_reader_handles_bom_semicolons_and_cp1252(tmp_path):
    semicolon = tmp_path / "semicolon.csv"
    semicolon.write_bytes("name;value\ncafé;1\n".encode("utf-8-sig"))
    loaded = read_table(semicolon, "semicolon.csv")
    assert loaded.meta["encoding"] == "utf-8-sig"
    assert loaded.meta["delimiter"] == ";"
    assert list(loaded.df.columns) == ["name", "value"]
    assert loaded.df.iloc[0, 0] == "café"

    windows = tmp_path / "windows.csv"
    windows.write_bytes("name,value\ncafé,2\n".encode("cp1252"))
    loaded_windows = read_table(windows, "windows.csv")
    assert loaded_windows.meta["encoding"] == "cp1252"
    assert loaded_windows.df.iloc[0, 0] == "café"


def test_report_library_listing_can_return_all_reports(monkeypatch, tmp_path):
    monkeypatch.setattr("app.storage.REPORTS_DIR", tmp_path)
    for i, title in enumerate(["Oldest", "Middle", "Newest"], start=1):
        folder = tmp_path / f"{i:012x}"
        folder.mkdir()
        (folder / "report.json").write_text(
            json.dumps({"id": folder.name, "report_title": title, "created_at": f"2026-01-0{i}T00:00:00+00:00"}),
            encoding="utf-8",
        )
    limited = list_reports(limit=2)
    assert [item["report_title"] for item in limited] == ["Newest", "Middle"]
    everything = list_reports(limit=None)
    assert [item["report_title"] for item in everything] == ["Newest", "Middle", "Oldest"]
