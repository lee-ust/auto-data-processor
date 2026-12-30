"""Tests for the optional tabular machine-learning workflow."""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from pypdf import PdfReader
from sklearn.base import BaseEstimator

from app import ml_engine, ml_planner, service
from app.config import SAMPLE_DIR
from app.ingest import (
    apply_ai_cleaning,
    basic_clean,
    coerce_numeric_columns,
    read_table,
)
from app.llm import normalize_plan
from app.ml_engine import (
    MLDataError,
    MODEL_SPECS,
    available_model_ids,
    prepare_ml_data,
    preview_dataset,
    target_capabilities,
    train_ml_workflow,
)
from app.ml_planner import plan_ml_workflow
from app.samples import ensure_samples
from app.storage import delete_report, report_dir, report_summary


CLASS_MODELS = ["logistic_regression", "random_forest", "extra_trees", "hist_gradient_boosting", "knn"]
REG_MODELS = ["linear_regression", "ridge", "random_forest", "hist_gradient_boosting", "knn"]


class _FailingEstimator(BaseEstimator):
    """A valid sklearn estimator that always fails during fitting."""

    def fit(self, X, y=None):
        raise RuntimeError("intentional fit failure")

    def predict(self, X):
        raise RuntimeError("intentional fit failure")


def _classification_frame(n: int = 120, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    category = rng.choice(["North", "South", "West"], size=n)
    score = 1.5 * x1 - 0.8 * x2 + np.where(category == "North", 0.7, 0.0) + rng.normal(0, 0.4, n)
    labels = np.array(["Low", "Mid", "High"])
    bins = np.quantile(score, [1 / 3, 2 / 3])
    target = labels[np.digitize(score, bins)]
    return pd.DataFrame(
        {
            "record_id": [f"R-{i:04d}" for i in range(n)],
            "x1": x1.round(3),
            "x2": x2.round(3),
            "category": category,
            "segment": target,
            "constant_flag": "same",
            "free_note": [f"note {i}" if i % 3 == 0 else "" for i in range(n)],
        }
    )


def _regression_frame(n: int = 140, seed: int = 11) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    category = rng.choice(["A", "B", "C"], size=n)
    price = 120 + 18 * x1 - 7 * x2 + np.where(category == "C", 9, 0.0) + rng.normal(0, 2.5, n)
    return pd.DataFrame(
        {
            "record_id": [f"R-{i:04d}" for i in range(n)],
            "x1": x1.round(3),
            "x2": x2.round(3),
            "category": category,
            "sale_price": price.round(2),
            "constant_flag": "same",
        }
    )


def _fake_ml_plan(task: str, models: list[str]):
    def fake(df, target, *, task_requested="auto", positive_class=None, profile=None):
        assert models and all(mid in MODEL_SPECS[task] for mid in models)
        return {
            "target": target,
            "task": task,
            "task_label": task.title(),
            "task_requested": task_requested,
            "task_source": "heuristic",
            "task_reason": "Synthetic test target.",
            "positive_class": positive_class,
            "positive_class_source": "user" if positive_class else None,
            "models": models,
            "models_source": "rules",
            "rationale": "Test shortlist.",
            "planner": {"name": None, "used_llm": False, "source": "rules", "latency_ms": 0, "error": None, "ollama_reachable": False},
            "validation_notes": [],
        }

    return fake


def test_preview_and_target_task_capabilities():
    cdf = _classification_frame()
    preview = preview_dataset(cdf)
    assert preview["ml_ready"] is True
    col = next(c for c in preview["columns"] if c["name"] == "segment")
    assert col["eligible_tasks"] == ["classification"]
    assert col["class_counts"] and len(col["class_counts"]) == 3
    assert preview["suggested_target"] == "segment"
    assert preview["suggested_task"] == "classification"
    # IDs and constants are never eligible targets.
    assert next(c for c in preview["columns"] if c["name"] == "record_id")["eligible"] is False
    assert next(c for c in preview["columns"] if c["name"] == "constant_flag")["eligible"] is False

    rdf = _regression_frame()
    rpreview = preview_dataset(rdf)
    rcol = next(c for c in rpreview["columns"] if c["name"] == "sale_price")
    assert rcol["eligible_tasks"] == ["regression"]
    assert rpreview["suggested_target"] == "sale_price"
    assert rpreview["suggested_task"] == "regression"

    # Iris suggests species (classification); cardiology suggests an adverse-event target.
    ensure_samples()
    iris = read_table(SAMPLE_DIR / "iris_measurements.xlsx", "iris_measurements.xlsx")
    idf = coerce_numeric_columns(basic_clean(iris.df, []), [])
    ipreview = preview_dataset(idf)
    assert ipreview["suggested_target"] == "species"
    assert ipreview["suggested_task"] == "classification"


def test_target_suggestions_rank_plausible_outcomes():
    rng = np.random.default_rng(321)
    n = 120
    titanic = pd.DataFrame(
        {
            "Passengerid": range(n),
            "Age": rng.integers(18, 75, n),
            "Fare": np.round(rng.uniform(5, 200, n), 2),
            "Sex": rng.choice(["male", "female"], n),
            "Pclass": rng.choice([1, 2, 3], n),
            "Embarked": rng.choice(["C", "Q", "S"], n),
            "2urvived": rng.choice([0, 1], n, p=[0.62, 0.38]),
        }
    )
    preview = preview_dataset(titanic)
    assert preview["suggested_target"] == "2urvived"
    assert preview["suggested_task"] == "classification"
    ranks = {c["name"]: c.get("suggestion_rank") for c in preview["columns"] if c["eligible"]}
    assert ranks["2urvived"] == 1
    assert ranks["Pclass"] > 1

    # "class" is a stronger outcome cue than "habitat" and must stay the top pick.
    mushrooms = pd.DataFrame(
        {
            "class": rng.choice(["edible", "poisonous"], n),
            "habitat": rng.choice(["woods", "grasses", "meadows", "paths"], n),
            "cap-shape": rng.choice(["bell", "convex", "flat"], n),
        }
    )
    assert preview_dataset(mushrooms)["suggested_target"] == "class"

    # With two similarly plausible ecological outcomes, earlier column order wins the tie.
    evolution = pd.DataFrame(
        {
            "Time": np.round(rng.uniform(0, 6, n), 2),
            "Habitat": rng.choice(["forest", "mixed", "savanna", "grassland"], n),
            "Cranial_Capacity": np.round(rng.uniform(140, 500, n), 1),
            "Diet": rng.choice(["dry fruits", "soft fruits", "meat"], n),
            "Skeleton": rng.choice(["light", "refined", "robust"], n),
        }
    )
    evo_preview = preview_dataset(evolution)
    assert evo_preview["suggested_target"] == "Habitat"
    evo_ranks = {c["name"]: c.get("suggestion_rank") for c in evo_preview["columns"] if c["eligible"]}
    assert evo_ranks["Habitat"] == 1


def test_planner_rules_fallback_respects_manual_task(monkeypatch):
    monkeypatch.setattr(
        ml_planner,
        "ollama_status",
        lambda: {"reachable": False, "ready": False, "model": None, "error": "offline", "available_models": []},
    )
    cdf = _classification_frame()
    cat_plan = plan_ml_workflow(cdf, "segment", task_requested="auto")
    assert cat_plan["task"] == "classification"
    assert cat_plan["task_source"] == "heuristic"
    assert cat_plan["models_source"] == "rules"
    assert len(cat_plan["models"]) >= 5
    assert cat_plan["planner"]["used_llm"] is False

    rdf = _regression_frame()
    reg_plan = plan_ml_workflow(rdf, "sale_price", task_requested="auto")
    assert reg_plan["task"] == "regression"
    assert len(reg_plan["models"]) >= 5
    # Manual override is recorded when it is valid.
    manual = plan_ml_workflow(rdf, "sale_price", task_requested="regression")
    assert manual["task_source"] == "user"
    # Forcing an incompatible task is a clear user-facing error.
    with pytest.raises(MLDataError):
        plan_ml_workflow(cdf, "segment", task_requested="regression")
    with pytest.raises(MLDataError):
        plan_ml_workflow(cdf, "record_id", task_requested="auto")


def test_classification_training_comparison_metrics_and_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("classification", CLASS_MODELS))
    df = _classification_frame()
    charts_dir = tmp_path / "charts"
    model_dir = tmp_path / "models"
    ml = train_ml_workflow(
        df, "segment", task_requested="auto",
        charts_dir=charts_dir, model_dir=model_dir, report_id="testclass001",
    )
    assert ml["task"] == "classification"
    assert ml["target"] == "segment"
    assert len(ml["leaderboard"]) == 5
    assert [r["rank"] for r in ml["leaderboard"]] == [1, 2, 3, 4, 5]
    best_id = ml["best_model"]["id"]
    assert best_id == ml["leaderboard"][0]["id"]
    assert ml["leaderboard"][0]["cv_mean"] == max(r["cv_mean"] for r in ml["leaderboard"])
    assert ml["selection_metric"]["key"] == "roc_auc_ovr"
    m = ml["metrics"]
    assert 0 <= m["accuracy"] <= 1 and 0 <= m["roc_auc"] <= 1 and 0 <= m["f1"] <= 1
    assert -1 <= m["mcc"] <= 1 and -1 <= m["cohen_kappa"] <= 1
    assert m["average_precision"] is not None
    assert len(m["per_class"]) == 3
    cm = m["confusion_matrix"]
    assert len(cm["labels"]) == 3 and sum(sum(row) for row in cm["matrix"]) == m["n_test"]
    assert len(ml["metrics_cards"]) == 4
    assert len(ml["train_metrics"]) > len(ml["metrics_cards"])
    assert ml["train_metrics"]["accuracy"] >= 0
    assert all(len(row["cv_scores"]) == ml["dataset"]["cv_folds"] for row in ml["leaderboard"])
    kinds = [c["kind"] for c in ml["charts"]]
    assert {"comparison", "roc", "confusion", "importance"} <= set(kinds)
    for c in ml["charts"]:
        assert (charts_dir / c["file"]).exists() and c["url"].startswith("/api/reports/testclass001/charts/")
    assert ml["feature_importance"]["items"]
    names = {it["feature"] for it in ml["feature_importance"]["items"]}
    assert "segment" not in names and "record_id" not in names and "constant_flag" not in names
    excluded_names = {x["name"] for x in ml["excluded_features"]}
    assert {"record_id", "constant_flag"} <= excluded_names
    assert (model_dir / "best_model.joblib").exists()
    payload = joblib.load(model_dir / "best_model.joblib")
    assert payload["target"] == "segment" and payload["task"] == "classification"
    assert hasattr(payload["pipeline"], "predict_proba")
    assert ml["model_file"]["url"].endswith("/model.joblib")
    assert ml["narrative"]["summary"] and ml["narrative"]["caveats"]


def test_nullable_string_and_numeric_features_with_missing_values_train(monkeypatch, tmp_path):
    """Pandas 3 nullable dtypes (pd.NA) must not poison the shared preprocessing."""
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("classification", CLASS_MODELS))
    df = _classification_frame(n=180, seed=21)
    rng = np.random.default_rng(22)
    category = df["category"].astype("string")
    category.loc[rng.random(len(category)) < 0.15] = pd.NA
    df["category"] = category
    df["x1"] = df["x1"].astype("Float64")
    df.loc[rng.random(len(df)) < 0.08, "x1"] = pd.NA
    missing_target_rows = rng.choice(len(df), size=6, replace=False)
    df["only_when_target_missing"] = np.nan
    df.loc[missing_target_rows, "segment"] = pd.NA
    df.loc[missing_target_rows, "only_when_target_missing"] = 1.0

    prepared = prepare_ml_data(df, "segment", "classification")
    assert prepared["X"]["category"].dtype == object
    assert prepared["X"]["x1"].dtype == "float64"
    assert prepared["X"]["category"].isna().any() and prepared["X"]["x1"].isna().any()
    assert "only_when_target_missing" not in prepared["X"].columns
    assert any(item["name"] == "only_when_target_missing" for item in prepared["excluded"])

    ml = train_ml_workflow(
        df, "segment", task_requested="auto",
        charts_dir=tmp_path / "charts", model_dir=tmp_path / "models", report_id="nullable001",
    )
    assert len(ml["leaderboard"]) == len(CLASS_MODELS)
    assert ml["failed_models"] == []
    assert (tmp_path / "models" / "best_model.joblib").exists()


def test_failed_planned_model_is_replaced_by_a_backup(monkeypatch, tmp_path):
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("classification", CLASS_MODELS))
    knn_spec = ml_engine.MODEL_SPECS["classification"]["knn"]
    monkeypatch.setitem(
        ml_engine.MODEL_SPECS["classification"],
        "knn",
        replace(knn_spec, builder=lambda: _FailingEstimator()),
    )
    ml = train_ml_workflow(
        _classification_frame(), "segment", task_requested="auto",
        charts_dir=tmp_path / "charts", model_dir=tmp_path / "models", report_id="fallback001",
    )
    assert len(ml["leaderboard"]) == len(CLASS_MODELS)
    assert [failed["id"] for failed in ml["failed_models"]] == ["knn"]
    assert any(row["id"] == "svc_rbf" for row in ml["leaderboard"])
    assert any(model["id"] == "svc_rbf" for model in ml["backup_models_used"])
    assert any("backup models" in warning for warning in ml["warnings"])


def test_all_candidate_failures_surface_the_real_reasons(monkeypatch, tmp_path):
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("classification", CLASS_MODELS))
    for model_id, spec in list(ml_engine.MODEL_SPECS["classification"].items()):
        monkeypatch.setitem(
            ml_engine.MODEL_SPECS["classification"],
            model_id,
            replace(spec, builder=lambda: _FailingEstimator()),
        )
    with pytest.raises(MLDataError) as caught:
        train_ml_workflow(
            _classification_frame(), "segment", task_requested="auto",
            charts_dir=tmp_path / "charts", model_dir=tmp_path / "models", report_id="allfail0001",
        )
    message = str(caught.value)
    assert "None of the" in message and "candidate models" in message
    assert "including backup candidates" in message
    assert "Logistic Regression: intentional fit failure" in message


def test_regression_training_metrics_charts_and_artifacts(monkeypatch, tmp_path):
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("regression", REG_MODELS))
    df = _regression_frame()
    charts_dir = tmp_path / "charts"
    model_dir = tmp_path / "models"
    ml = train_ml_workflow(
        df, "sale_price", task_requested="auto",
        charts_dir=charts_dir, model_dir=model_dir, report_id="testregr0001",
    )
    assert ml["task"] == "regression"
    assert len(ml["leaderboard"]) == 5
    assert ml["selection_metric"]["key"] == "r2"
    m = ml["metrics"]
    assert m["r2"] is not None and m["r2"] > 0.5
    assert m["rmse"] > 0 and m["mae"] > 0 and m["mape"] is not None
    assert m["max_error"] >= m["mae"] > 0
    assert m["residual_p05"] <= m["residual_p95"]
    assert ml["train_metrics"]["r2"] >= m["r2"] - 0.2
    assert all(len(row["cv_scores"]) == ml["dataset"]["cv_folds"] for row in ml["leaderboard"])
    assert ml["best_model"]["cv_mean"] == ml["leaderboard"][0]["cv_mean"]
    kinds = [c["kind"] for c in ml["charts"]]
    assert {"comparison", "predicted_actual", "residuals", "importance"} <= set(kinds)
    for c in ml["charts"]:
        assert (charts_dir / c["file"]).exists()
    assert ml["feature_importance"]["items"][0]["feature"] in {"x1", "x2", "category"}
    assert (model_dir / "best_model.joblib").exists()
    artifact = joblib.load(model_dir / "best_model.joblib")
    assert artifact["task"] == "regression"
    assert ml["metrics_cards"][0]["label"] == "R²"
    assert ml["narrative"]["summary"]


def test_model_report_pdfs_and_add_model_flow(monkeypatch, tmp_path):
    """End-to-end service test using a small synthetic CSV, with both planners stubbed."""
    monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("classification", CLASS_MODELS))

    def fake_stat_plan(profile):
        plan = normalize_plan({}, profile, source="rules")
        plan.update({"model": None, "ready": False, "ollama_reachable": True, "latency_ms": 1, "error": "test", "available_models": []})
        plan["source"] = "rules"
        return plan

    # Only the planner is stubbed; PDF generation, reconstruction and artifact logic run for real.
    monkeypatch.setattr(service, "plan_analysis", fake_stat_plan)
    df = _classification_frame()
    # Add a continuous target so the report can later be re-trained as a regression model.
    rng = np.random.default_rng(99)
    df["sale_price"] = np.round(140 + 12 * df["x1"] + 5 * df["x2"] + rng.normal(0, 3, len(df)), 2)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    report = service.build_report(
        csv_bytes,
        "model_fixture.csv",
        ml_config={"target": "segment", "task": "auto", "positive_class": None},
    )
    try:
        assert report["ml"] and report["ml"]["task"] == "classification"
        assert report["pdf_available"] is True
        assert report["ml"]["model_report_available"] is True
        directory = report_dir(report["id"])
        assert (directory / "report.pdf").exists() and (directory / "model_report.pdf").exists()
        assert (directory / "models" / "best_model.joblib").exists()
        main_reader = PdfReader(str(directory / "report.pdf"))
        model_reader = PdfReader(str(directory / "model_report.pdf"))
        assert len(main_reader.pages) >= 8
        assert len(model_reader.pages) >= 4
        model_text = "\n".join((p.extract_text() or "") for p in model_reader.pages[:3])
        assert "MODEL PERFORMANCE REPORT" in model_text
        assert "Model leaderboard" in model_text
        model_full_text = "\n".join((p.extract_text() or "") for p in model_reader.pages)
        assert "Evaluation detail" in model_full_text and "Training" in model_full_text
        summary = report_summary(report)
        assert summary["has_ml"] is True and summary["ml_task"] == "classification"
        assert summary["ml_best_model"] and summary["ml_target"] == "segment"

        # Try-the-model interface: field schema, valid prediction, and clear validation errors.
        inputs = service.get_model_inputs(report["id"])
        assert inputs["task"] == "classification" and inputs["target"] == "segment"
        by_name = {field["name"]: field for field in inputs["features"]}
        assert set(by_name) == {"x1", "x2", "category", "sale_price"}
        assert by_name["x1"]["kind"] == "numeric"
        # The synthetic x1/x2 values are standard-normal, so their min/max straddle zero.
        assert by_name["x1"]["min"] < 0 < by_name["x1"]["max"]
        assert by_name["category"]["kind"] == "categorical"
        assert {option["label"] for option in by_name["category"]["options"]} == {"North", "South", "West"}
        assert by_name["category"]["default"] in {"North", "South", "West"}
        values = {field["name"]: field["default"] for field in inputs["features"]}
        prediction = service.predict_with_model(report["id"], values)
        assert prediction["task"] == "classification"
        assert prediction["prediction"] in {"Low", "Mid", "High"}
        assert prediction["predicted_class"] == prediction["prediction"]
        probabilities = prediction["probabilities"]
        assert len(probabilities) == 3
        assert abs(sum(item["probability"] for item in probabilities) - 1) < 0.01
        assert probabilities == sorted(probabilities, key=lambda item: -item["probability"])
        assert prediction["predicted_probability"] == max(item["probability"] for item in probabilities)
        assert prediction["warnings"] == []

        blank = service.predict_with_model(report["id"], {**values, "x1": ""})
        assert any("learned defaults" in warning and "X1" in warning for warning in blank["warnings"])
        extrapolated = service.predict_with_model(report["id"], {**values, "x1": by_name["x1"]["max"] + 10})
        assert any("outside the range" in warning and "X1" in warning for warning in extrapolated["warnings"])
        with pytest.raises(MLDataError):
            service.predict_with_model(report["id"], {**values, "category": "Atlantis"})
        with pytest.raises(MLDataError):
            service.predict_with_model(report["id"], {**values, "x1": "not a number"})
        with pytest.raises(MLDataError):
            service.predict_with_model(report["id"], {**values, "habitat": "North"})
        assert report["ml"]["model_report_available"] is True

        # Add/replace with a regression model through the existing-report endpoint path.
        monkeypatch.setattr(ml_planner, "plan_ml_workflow", _fake_ml_plan("regression", REG_MODELS))
        updated = service.add_model_to_report(report["id"], target="sale_price", task="auto")
        assert updated["ml"]["task"] == "regression"
        assert updated["ml"]["target"] == "sale_price"
        assert updated["ml"]["model_report_available"] is True
        reg_reader = PdfReader(str(directory / "model_report.pdf"))
        reg_text = "\n".join((p.extract_text() or "") for p in reg_reader.pages[:3])
        assert "Predicting Sale" in reg_text
        assert updated["ml"]["charts"] and all((directory / "charts" / c["file"]).exists() for c in updated["ml"]["charts"])
        # Stale classification-only charts are removed when the task changes.
        assert not (directory / "charts" / "ml_2_roc.png").exists()

        reg_inputs = service.get_model_inputs(report["id"])
        assert reg_inputs["task"] == "regression" and reg_inputs["target"] == "sale_price"
        assert reg_inputs["target_summary"]["n"] == len(df)
        reg_values = {field["name"]: field["default"] for field in reg_inputs["features"]}
        reg_prediction = service.predict_with_model(report["id"], reg_values)
        assert reg_prediction["task"] == "regression"
        assert isinstance(reg_prediction["prediction"], float)
        assert reg_prediction["predicted_value"] == reg_prediction["prediction"]
        assert "probabilities" not in reg_prediction

        # Incompatible manual task returns a ready-to-display MLDataError.
        with pytest.raises(MLDataError):
            service.add_model_to_report(report["id"], target="segment", task="regression")
    finally:
        delete_report(report["id"])
