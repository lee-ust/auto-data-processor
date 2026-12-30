"""Tabular machine-learning workflow for Lumen.

The engine trains and compares common classifiers or regressors inside a
scikit-learn pipeline, selects the winner by cross-validation on the training
split only, and evaluates it once on a held-out test set. The local LLM selects
the task/positive class and a diverse shortlist of model families; deterministic
code performs all preprocessing, fitting, and evaluation.
"""

from __future__ import annotations

import logging
import math
import re
import time
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import (
    ExtraTreesClassifier,
    ExtraTreesRegressor,
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import (
    ElasticNet,
    Lasso,
    LinearRegression,
    LogisticRegression,
    Ridge,
)
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    cohen_kappa_score,
    confusion_matrix,
    explained_variance_score,
    f1_score,
    log_loss,
    matthews_corrcoef,
    max_error,
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    median_absolute_error,
    precision_recall_fscore_support,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, label_binarize
from sklearn.svm import SVC, SVR

from .ingest import infer_kind, profile_dataframe
from .stats_engine import label_column


logger = logging.getLogger("lumen.ml")

ML_RANDOM_STATE = 42
ML_TEST_SIZE = 0.2
ML_MAX_ROWS = 20_000
ML_MIN_ROWS = 30
ML_MAX_CLASSES = 12
ML_MIN_CLASS_COUNT = 3
ML_MAX_MODELS = 10

try:  # optional gradient-boosting libraries
    from xgboost import XGBClassifier, XGBRegressor

    HAS_XGBOOST = True
except Exception:  # pragma: no cover - depends on the local environment
    XGBClassifier = XGBRegressor = None  # type: ignore[assignment]
    HAS_XGBOOST = False

try:
    from lightgbm import LGBMClassifier, LGBMRegressor

    HAS_LIGHTGBM = True
except Exception:  # pragma: no cover - depends on the local environment
    LGBMClassifier = LGBMRegressor = None  # type: ignore[assignment]
    HAS_LIGHTGBM = False


class MLDataError(ValueError):
    """A user-facing problem with the predictive modelling request."""


@dataclass(frozen=True)
class MLModelSpec:
    id: str
    name: str
    family: str
    task: str
    builder: Callable[[], Any]
    description: str
    max_rows: int | None = None
    min_rows: int = ML_MIN_ROWS

    @property
    def display_name(self) -> str:
        return self.name

    @property
    def prompt_line(self) -> str:
        limits = ""
        if self.max_rows is not None:
            limits = f" (use only with ≤{self.max_rows:,} rows)"
        return f"{self.id}: {self.name} — {self.family}; {self.description}{limits}"


def _build_model_specs() -> dict[str, dict[str, MLModelSpec]]:
    cls: list[MLModelSpec] = [
        MLModelSpec(
            "logistic_regression", "Logistic Regression", "Linear model", "classification",
            lambda: LogisticRegression(max_iter=3000, random_state=ML_RANDOM_STATE),
            "fast, interpretable linear baseline; good with many features",
        ),
        MLModelSpec(
            "random_forest", "Random Forest", "Tree ensemble", "classification",
            lambda: RandomForestClassifier(n_estimators=300, random_state=ML_RANDOM_STATE, n_jobs=-1),
            "robust nonlinear tree ensemble that captures interactions",
        ),
        MLModelSpec(
            "extra_trees", "Extra Trees", "Tree ensemble", "classification",
            lambda: ExtraTreesClassifier(n_estimators=300, random_state=ML_RANDOM_STATE, n_jobs=-1),
            "randomised tree ensemble; fast and lower variance than a single tree",
        ),
        MLModelSpec(
            "hist_gradient_boosting", "Histogram Gradient Boosting", "Gradient boosting", "classification",
            lambda: HistGradientBoostingClassifier(random_state=ML_RANDOM_STATE, max_iter=250, learning_rate=0.08),
            "fast histogram gradient boosting; a strong general tabular baseline",
        ),
        MLModelSpec(
            "gradient_boosting", "Gradient Boosting", "Gradient boosting", "classification",
            lambda: GradientBoostingClassifier(random_state=ML_RANDOM_STATE, n_estimators=160, learning_rate=0.07, max_depth=3),
            "classic boosted trees; accurate on small and medium data",
        ),
        MLModelSpec(
            "svc_rbf", "Support Vector Machine (RBF)", "Kernel method", "classification",
            lambda: SVC(kernel="rbf", C=1.0, probability=True, random_state=ML_RANDOM_STATE, cache_size=500),
            "kernel SVM for smooth nonlinear boundaries; slower on large data",
            max_rows=6000,
        ),
        MLModelSpec(
            "knn", "K-Nearest Neighbours", "Instance-based", "classification",
            lambda: KNeighborsClassifier(n_neighbors=7, weights="distance", n_jobs=-1),
            "local instance-based learner; useful for clustered or low-dimensional patterns",
        ),
        MLModelSpec(
            "gaussian_nb", "Gaussian Naive Bayes", "Probabilistic", "classification",
            lambda: GaussianNB(),
            "very fast probabilistic baseline with strong independence assumptions",
        ),
        MLModelSpec(
            "lda", "Linear Discriminant Analysis", "Linear model", "classification",
            lambda: LinearDiscriminantAnalysis(),
            "fast linear classifier that works well on small data",
        ),
        MLModelSpec(
            "mlp", "Neural Network (MLP)", "Neural network", "classification",
            lambda: MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=400, random_state=ML_RANDOM_STATE, early_stopping=True, n_iter_no_change=15, validation_fraction=0.12),
            "small feed-forward neural network for flexible nonlinear patterns",
            max_rows=6000, min_rows=80,
        ),
    ]
    reg: list[MLModelSpec] = [
        MLModelSpec(
            "linear_regression", "Linear Regression", "Linear model", "regression",
            lambda: LinearRegression(),
            "interpretable least-squares baseline; good for linear trends",
        ),
        MLModelSpec(
            "ridge", "Ridge Regression", "Regularised linear model", "regression",
            lambda: Ridge(alpha=1.0),
            "L2-regularised linear model; stable with correlated features",
        ),
        MLModelSpec(
            "lasso", "Lasso Regression", "Regularised linear model", "regression",
            lambda: Lasso(alpha=0.01, max_iter=20000, random_state=ML_RANDOM_STATE),
            "L1-regularised linear model that can shrink weak coefficients to zero",
        ),
        MLModelSpec(
            "elastic_net", "Elastic Net", "Regularised linear model", "regression",
            lambda: ElasticNet(alpha=0.01, l1_ratio=0.5, max_iter=20000, random_state=ML_RANDOM_STATE),
            "combined L1/L2 regularisation for correlated numeric predictors",
        ),
        MLModelSpec(
            "random_forest", "Random Forest", "Tree ensemble", "regression",
            lambda: RandomForestRegressor(n_estimators=300, random_state=ML_RANDOM_STATE, n_jobs=-1),
            "nonlinear tree ensemble that captures interactions and thresholds",
        ),
        MLModelSpec(
            "extra_trees", "Extra Trees", "Tree ensemble", "regression",
            lambda: ExtraTreesRegressor(n_estimators=300, random_state=ML_RANDOM_STATE, n_jobs=-1),
            "randomised tree ensemble; fast and often lower variance",
        ),
        MLModelSpec(
            "hist_gradient_boosting", "Histogram Gradient Boosting", "Gradient boosting", "regression",
            lambda: HistGradientBoostingRegressor(random_state=ML_RANDOM_STATE, max_iter=300, learning_rate=0.08),
            "fast histogram gradient boosting; a strong general tabular baseline",
        ),
        MLModelSpec(
            "gradient_boosting", "Gradient Boosting", "Gradient boosting", "regression",
            lambda: GradientBoostingRegressor(random_state=ML_RANDOM_STATE, n_estimators=200, learning_rate=0.06, max_depth=3),
            "classic boosted trees for nonlinear continuous outcomes",
        ),
        MLModelSpec(
            "svr_rbf", "Support Vector Regression (RBF)", "Kernel method", "regression",
            lambda: SVR(kernel="rbf", C=1.0, epsilon=0.1, cache_size=500),
            "kernel regression for smooth nonlinear relationships; slower on large data",
            max_rows=6000,
        ),
        MLModelSpec(
            "knn", "K-Nearest Neighbours", "Instance-based", "regression",
            lambda: KNeighborsRegressor(n_neighbors=7, weights="distance", n_jobs=-1),
            "local instance-based regression; useful for low-dimensional smooth patterns",
        ),
        MLModelSpec(
            "mlp", "Neural Network (MLP)", "Neural network", "regression",
            lambda: MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=500, random_state=ML_RANDOM_STATE, early_stopping=True, n_iter_no_change=20, validation_fraction=0.12),
            "small feed-forward neural network for flexible nonlinear relationships",
            max_rows=6000, min_rows=80,
        ),
    ]
    if HAS_XGBOOST:
        cls.append(
            MLModelSpec(
                "xgboost", "XGBoost", "Gradient boosting (XGBoost)", "classification",
                lambda: XGBClassifier(n_estimators=350, max_depth=4, learning_rate=0.06, subsample=0.9, colsample_bytree=0.9, random_state=ML_RANDOM_STATE, n_jobs=-1, tree_method="hist", verbosity=0),
                "regularised boosted trees; often strong on structured tabular data",
            )
        )
        reg.append(
            MLModelSpec(
                "xgboost", "XGBoost", "Gradient boosting (XGBoost)", "regression",
                lambda: XGBRegressor(n_estimators=350, max_depth=4, learning_rate=0.06, subsample=0.9, colsample_bytree=0.9, random_state=ML_RANDOM_STATE, n_jobs=-1, tree_method="hist", verbosity=0),
                "regularised boosted trees; often strong on structured tabular data",
            )
        )
    if HAS_LIGHTGBM:
        cls.append(
            MLModelSpec(
                "lightgbm", "LightGBM", "Gradient boosting (LightGBM)", "classification",
                lambda: LGBMClassifier(n_estimators=350, learning_rate=0.06, num_leaves=31, subsample=0.9, subsample_freq=1, colsample_bytree=0.9, random_state=ML_RANDOM_STATE, n_jobs=-1, verbosity=-1),
                "leaf-wise gradient boosting; fast and accurate on larger tabular data",
            )
        )
        reg.append(
            MLModelSpec(
                "lightgbm", "LightGBM", "Gradient boosting (LightGBM)", "regression",
                lambda: LGBMRegressor(n_estimators=350, learning_rate=0.06, num_leaves=31, subsample=0.9, subsample_freq=1, colsample_bytree=0.9, random_state=ML_RANDOM_STATE, n_jobs=-1, verbosity=-1),
                "leaf-wise gradient boosting; fast and accurate on larger tabular data",
            )
        )
    return {"classification": {s.id: s for s in cls}, "regression": {s.id: s for s in reg}}


MODEL_SPECS = _build_model_specs()

DEFAULT_ORDER = {
    "classification": [
        "logistic_regression", "random_forest", "extra_trees",
        "hist_gradient_boosting", "svc_rbf", "knn", "xgboost", "lightgbm",
        "gradient_boosting", "gaussian_nb", "lda", "mlp",
    ],
    "regression": [
        "linear_regression", "ridge", "random_forest", "extra_trees",
        "hist_gradient_boosting", "svr_rbf", "knn", "xgboost", "lightgbm",
        "lasso", "elastic_net", "gradient_boosting", "mlp",
    ],
}


def task_label(task: str) -> str:
    return {"classification": "Classification", "regression": "Regression"}.get(task, str(task).title())


def _target_limits_ok(spec: MLModelSpec, n_rows: int) -> bool:
    if n_rows < spec.min_rows:
        return False
    if spec.max_rows is not None and n_rows > spec.max_rows:
        return False
    return True


def available_model_specs(task: str, n_rows: int) -> list[MLModelSpec]:
    task = task if task in MODEL_SPECS else "classification"
    order = DEFAULT_ORDER[task]
    specs = MODEL_SPECS[task]
    out = [specs[mid] for mid in order if mid in specs and _target_limits_ok(specs[mid], n_rows)]
    return out


def available_model_ids(task: str, n_rows: int) -> list[str]:
    return [spec.id for spec in available_model_specs(task, n_rows)]


def default_model_ids(task: str, n_rows: int) -> list[str]:
    ids = available_model_ids(task, n_rows)
    if len(ids) <= 8:
        return ids
    # Keep the shortlist diverse and practical; the LLM can choose others.
    return ids[:8]


def model_catalog_for_prompt(n_rows: int) -> dict[str, list[dict[str, str]]]:
    catalog: dict[str, list[dict[str, str]]] = {}
    for task in ("classification", "regression"):
        catalog[task] = [
            {"id": s.id, "name": s.name, "family": s.family, "description": s.description}
            for s in available_model_specs(task, n_rows)
        ]
    return catalog


def _label_value(value: Any) -> str:
    if isinstance(value, (bool, np.bool_)):
        return "True" if bool(value) else "False"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        f = float(value)
        if math.isfinite(f) and float(f).is_integer():
            return str(int(f))
        return f"{f:g}"
    return str(value).strip()


def target_capabilities(series: pd.Series, name: str, n_rows: int, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return which ML tasks a target column can support, plus class info."""
    result: dict[str, Any] = {
        "name": name,
        "eligible_tasks": [],
        "suggested_task": None,
        "classes": [],
        "class_counts": [],
        "suggested_positive_class": None,
        "reason": "",
        "missing_pct": round(float(series.isna().mean()) * 100, 2) if len(series) else 0.0,
    }
    if meta is not None:
        if meta.get("identifier_suspect"):
            result["reason"] = "Record identifiers are not suitable prediction targets."
            return result
        if meta.get("constant") or int(meta.get("unique", 0)) <= 1:
            result["reason"] = "Constant columns have nothing to predict."
            return result
        if float(meta.get("missing_pct") or 0) >= 50:
            result["reason"] = f"Too many missing target values ({float(meta.get('missing_pct') or 0):.0f}%)."
            return result
        kind = str(meta.get("kind") or infer_kind(series, name))
    else:
        kind = infer_kind(series, name)
    if kind in {"datetime", "text"}:
        result["reason"] = "Date/time and free-text columns are not eligible tabular targets."
        return result
    nonnull = series.dropna()
    if len(nonnull) < ML_MIN_ROWS:
        result["reason"] = f"At least {ML_MIN_ROWS} non-missing target values are needed."
        return result
    if kind == "categorical":
        labels = nonnull.map(_label_value).astype(str).str.strip()
        labels = labels[labels != ""]
        if len(labels) < ML_MIN_ROWS:
            result["reason"] = f"At least {ML_MIN_ROWS} non-missing target values are needed."
            return result
        counts = labels.value_counts()
        k = int(counts.size)
        if 2 <= k <= ML_MAX_CLASSES:
            if int(counts.min()) >= ML_MIN_CLASS_COUNT:
                classes = sorted(str(v) for v in counts.index)
                result["classes"] = classes
                result["class_counts"] = [int(counts[c]) for c in classes]
                result["eligible_tasks"] = ["classification"]
                result["suggested_task"] = "classification"
                result["reason"] = f"Categorical target with {k} classes."
                minority = min(classes, key=lambda c: (int(counts[c]), c))
                if k == 2:
                    result["suggested_positive_class"] = minority
                return result
            result["reason"] = f"Each class needs at least {ML_MIN_CLASS_COUNT} examples for model comparison."
            return result
        if k < 2:
            result["reason"] = "The target needs at least two classes."
        else:
            result["reason"] = f"Too many target classes ({k}); Lumen supports up to {ML_MAX_CLASSES}."
        return result

    # numeric target
    numeric = pd.to_numeric(nonnull, errors="coerce").dropna()
    numeric = numeric[np.isfinite(numeric.to_numpy(dtype=float))]
    if len(numeric) < ML_MIN_ROWS:
        result["reason"] = f"At least {ML_MIN_ROWS} non-missing numeric target values are needed."
        return result
    uniq = int(numeric.nunique())
    if uniq <= 1:
        result["reason"] = "Constant target."
        return result
    integral = bool(np.allclose(numeric.to_numpy(dtype=float), np.round(numeric.to_numpy(dtype=float))))
    tasks: list[str] = []
    if integral and 2 <= uniq <= ML_MAX_CLASSES:
        labels = numeric.map(_label_value).astype(str)
        counts = labels.value_counts()
        if int(counts.min()) >= ML_MIN_CLASS_COUNT:
            classes = sorted(str(v) for v in counts.index)
            result["classes"] = classes
            result["class_counts"] = [int(counts[c]) for c in classes]
            tasks.append("classification")
            minority = min(classes, key=lambda c: (int(counts[c]), c))
            if uniq == 2:
                result["suggested_positive_class"] = minority
    if uniq >= 8:
        tasks.append("regression")
    if not tasks:
        if integral and 2 <= uniq <= ML_MAX_CLASSES:
            result["reason"] = f"Each class needs at least {ML_MIN_CLASS_COUNT} examples for classification."
        else:
            result["reason"] = "A numeric target needs at least 8 distinct values for regression (or integer-coded classes with enough examples)."
        return result
    result["eligible_tasks"] = tasks
    if "classification" in tasks and (integral and uniq <= ML_MAX_CLASSES):
        result["suggested_task"] = "classification"
        result["reason"] = f"Integer-coded target with {uniq} classes."
    else:
        result["suggested_task"] = "regression"
        result["reason"] = f"Continuous numeric target with {uniq} distinct values."
    return result


_OUTCOME_HINTS_STRONG = (
    "target", "label", "outcome", "response", "diagnosis", "disease", "survived",
    "survival", "mortality", "readmission", "churn", "default", "fraud", "price",
    "sales", "revenue", "profit", "yield", "rating", "charges", "adverse", "species",
    "class",
)
_OUTCOME_HINTS_MEDIUM = (
    "result", "status", "risk", "event", "habitat", "diet", "grade", "quality", "score", "segment",
)
# Design, identifier and descriptive columns are valid predictors but are rarely
# the outcome a user wants to predict. These are compared as name tokens, not as
# arbitrary substrings, so "Pclass" is not mistaken for "class".
_FEATURE_NAME_HINTS = frozenset(
    {
        "pclass", "passenger", "passengerid", "ticket", "cabin", "embarked", "fare",
        "sex", "gender", "treatment", "arm", "group", "site", "center", "centre",
        "clinic", "smoking", "intervention", "dose", "fold", "split", "study",
        "studyname", "region", "zone", "location", "country", "island", "stage",
        "clutch", "date", "time", "year", "id", "identifier", "code", "key", "index",
        "row", "name", "sample", "record", "patient",
    }
)


def _target_name_tokens(name: str) -> list[str]:
    """Split camelCase/snake_case names into lowercase alphanumeric tokens."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(name))
    return re.findall(r"[a-z0-9]+", spaced.lower())


def _target_priority(name: str, position: int, n_columns: int) -> tuple[float, int]:
    """Rank how likely a column is to be a useful prediction target.

    Exact outcome words dominate; fuzzy matching catches common header mangling
    such as "2urvived" for "survived". Known feature / design names are
    de-prioritised. For columns without outcome evidence, column position is a
    small tie-break (many tidy datasets put the target last). When several
    columns have outcome-like names, the earlier one wins the tie (for example
    "Habitat" before "Diet"), and position never overrides clear evidence.
    """
    tokens = _target_name_tokens(name)
    token_set = set(tokens)
    joined = "".join(tokens)
    feature_hit = bool(token_set & _FEATURE_NAME_HINTS) or joined in _FEATURE_NAME_HINTS
    strong = [hint for hint in _OUTCOME_HINTS_STRONG if hint in token_set]
    medium = [hint for hint in _OUTCOME_HINTS_MEDIUM if hint in token_set]
    score = 0.0
    hinted = False
    if strong:
        score = 12.0
        hinted = True
    elif medium:
        score = 6.0
        hinted = True
    elif not feature_hit and len(joined) >= 5:
        # Fuzzy whole-name matching handles typos/prefixes such as "2urvived"
        # and singular forms such as "Specie".
        best_ratio, best_hint = 0.0, None
        for hint in (*_OUTCOME_HINTS_STRONG, *_OUTCOME_HINTS_MEDIUM):
            if abs(len(joined) - len(hint)) > 2:
                continue
            ratio = SequenceMatcher(None, joined, hint).ratio()
            if ratio > best_ratio:
                best_ratio, best_hint = ratio, hint
        if best_hint is not None and best_ratio >= 0.86:
            score = 10.0 if best_hint in _OUTCOME_HINTS_STRONG else 5.0
            hinted = True
    if feature_hit:
        score -= 7.0
    if hinted:
        return score, -position
    position_bonus = 2.0 * (position / max(1, n_columns - 1))
    return score + position_bonus, position


def preview_dataset(df: pd.DataFrame) -> dict[str, Any]:
    """Preview which columns can be ML targets and what task they imply."""
    profile = profile_dataframe(df, include_candidates=False)
    n_rows = int(len(df))
    columns: list[dict[str, Any]] = []
    for position, meta in enumerate(profile["columns"]):
        name = meta["name"]
        caps = target_capabilities(df[name], name, n_rows, meta)
        columns.append(
            {
                "name": name,
                "label": label_column(name),
                "kind": meta["kind"],
                "unique": int(meta.get("unique", 0)),
                "missing_pct": float(meta.get("missing_pct", 0)),
                "eligible_tasks": caps["eligible_tasks"],
                "classes": caps["classes"],
                "class_counts": caps["class_counts"],
                "suggested_positive_class": caps["suggested_positive_class"],
                "eligible": bool(caps["eligible_tasks"]),
                "reason": caps["reason"],
                "_priority": _target_priority(name, position, len(profile["columns"])),
                "_position": position,
            }
        )
    eligible_cols = [c for c in columns if c["eligible"]]
    suggested = None
    if eligible_cols:
        suggested = max(eligible_cols, key=lambda c: c["_priority"])
        suggested_name = suggested["name"]
        ranked = sorted(eligible_cols, key=lambda c: c["_priority"], reverse=True)
        for rank, column in enumerate(ranked, start=1):
            column["suggestion_rank"] = rank
        for c in columns:
            c["suggested"] = c["name"] == suggested_name
    else:
        for c in columns:
            c["suggested"] = False
    for c in columns:
        c.setdefault("suggestion_rank", None)
        c.pop("_priority", None)
        c.pop("_position", None)
    notes: list[str] = []
    if n_rows < ML_MIN_ROWS:
        notes.append(f"At least {ML_MIN_ROWS} rows are needed to compare predictive models.")
    if not eligible_cols:
        notes.append("No column is currently suitable as a prediction target. A target should be categorical with 2–12 classes, or numeric with enough distinct values for regression.")
    elif len(columns) < 2:
        notes.append("At least two columns are needed: a target and one or more predictors.")
    ml_ready = n_rows >= ML_MIN_ROWS and bool(eligible_cols) and len(columns) >= 2
    suggested_task = None
    if suggested is not None:
        caps = target_capabilities(df[suggested["name"]], suggested["name"], n_rows)
        suggested_task = caps.get("suggested_task")
    return {
        "rows": n_rows,
        "columns": int(len(df.columns)),
        "ml_ready": bool(ml_ready),
        "suggested_target": suggested["name"] if suggested is not None else None,
        "suggested_task": suggested_task,
        "columns": columns,
        "notes": notes,
    }


def _categorical_feature_value(value: Any) -> Any:
    """Return a plain Python string, or np.nan for a missing/empty level."""
    if value is None:
        return np.nan
    try:
        if bool(pd.isna(value)):
            return np.nan
    except (TypeError, ValueError):
        pass
    text = _label_value(value)
    return text if text != "" else np.nan


def prepare_ml_data(
    df: pd.DataFrame,
    target: str,
    task: str,
    *,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Prepare features and target for a given task. Raises MLDataError."""
    if target not in df.columns:
        raise MLDataError(f"Target column '{target}' was not found in the cleaned dataset.")
    if task not in {"classification", "regression"}:
        raise MLDataError("Choose either classification or regression.")
    if profile is None:
        profile = profile_dataframe(df, include_candidates=False)
    meta_by_name = {c["name"]: c for c in profile["columns"]}
    target_meta = meta_by_name[target]
    caps = target_capabilities(df[target], target, len(df), target_meta)
    if task not in caps["eligible_tasks"]:
        detail = caps.get("reason") or "This target does not support the requested task."
        raise MLDataError(f"'{target}' cannot be used for {task}: {detail}")

    feature_names: list[str] = []
    excluded: list[dict[str, str]] = []
    feature_meta: list[dict[str, str]] = []
    for name in df.columns:
        if name == target:
            continue
        meta = meta_by_name[name]
        reason = None
        if meta.get("identifier_suspect"):
            reason = "Record identifier"
        elif meta.get("constant"):
            reason = "Constant column"
        elif float(meta.get("missing_pct") or 0) >= 50:
            reason = f"Mostly missing ({float(meta.get('missing_pct') or 0):.0f}%)"
        elif meta["kind"] == "datetime":
            reason = "Date/time fields are not used as features in this version"
        elif meta["kind"] == "text":
            reason = "Free-text field"
        elif meta["kind"] == "categorical" and int(meta.get("unique", 0)) > 30:
            reason = f"High-cardinality category ({int(meta.get('unique', 0))} levels)"
        if reason:
            excluded.append({"name": name, "label": label_column(name), "reason": reason})
            continue
        feature_names.append(name)
        feature_meta.append(
            {
                "name": name,
                "label": label_column(name),
                "kind": "numeric" if meta["kind"] == "numeric" else "categorical",
            }
        )
    if not feature_names:
        raise MLDataError(
            "No usable predictor columns remain after excluding identifiers, constants, dates, free text, mostly-missing fields, and high-cardinality categories."
        )

    source = df[[target] + feature_names].copy()
    rows_before = int(len(source))
    if task == "classification":
        # Work with plain Python strings: pandas 3 nullable StringDtype values
        # (especially pd.NA) break scikit-learn's object-array missing-value mask.
        nonmissing = source[target].notna().to_numpy(dtype=bool)
        labels = pd.Series(
            [_label_value(v) for v in source.loc[nonmissing, target].tolist()],
            dtype="object",
            name=target,
        )
        keep = labels.ne("").to_numpy(dtype=bool)
        y = labels.loc[keep].reset_index(drop=True)
        X = source.loc[nonmissing, feature_names].reset_index(drop=True).loc[keep].reset_index(drop=True)
        counts = y.value_counts()
        if counts.size < 2:
            raise MLDataError("Classification needs at least two classes in the target after removing missing values.")
        if counts.size > ML_MAX_CLASSES:
            raise MLDataError(
                f"'{target}' has {counts.size} classes; Lumen supports up to {ML_MAX_CLASSES} for model comparison."
            )
        if int(counts.min()) < ML_MIN_CLASS_COUNT:
            raise MLDataError(
                f"Each class needs at least {ML_MIN_CLASS_COUNT} examples; '{counts.idxmin()}' has only {int(counts.min())}."
            )
        classes = sorted(str(v) for v in counts.index)
        class_counts = [{"label": c, "count": int(counts[c])} for c in classes]
    else:
        numeric_y = pd.to_numeric(source[target], errors="coerce")
        numeric_values = numeric_y.to_numpy(dtype="float64", na_value=np.nan)
        mask = np.isfinite(numeric_values)
        X = source.loc[mask, feature_names].reset_index(drop=True)
        y = pd.Series(numeric_values[mask], name=target)
        classes = []
        class_counts = []
        if y.nunique() < 8 or float(y.std(ddof=0)) <= 0:
            raise MLDataError("The regression target needs at least 8 distinct numeric values and non-zero variance.")

    # Normalise feature dtypes before scikit-learn sees them. Pandas 3 keeps
    # textual columns as nullable StringDtype with pd.NA, and SimpleImputer's
    # missing-value mask raises "boolean value of NA is ambiguous" on those.
    # Training therefore uses float64 (NaN for missing) numeric columns and
    # object-dtype strings (np.nan for missing) categorical columns.
    X = X.copy()
    for meta in feature_meta:
        name = meta["name"]
        if meta["kind"] == "numeric":
            values = pd.to_numeric(X[name], errors="coerce").to_numpy(dtype="float64", na_value=np.nan).copy()
            values[~np.isfinite(values)] = np.nan
            X[name] = values
        else:
            X[name] = pd.Series(
                [_categorical_feature_value(v) for v in X[name].tolist()],
                index=X.index,
                dtype="object",
            )
    # A predictor can become completely empty after dropping rows with a
    # missing target (for example a lab value recorded only when the target is
    # absent). Remove such columns explicitly rather than letting every
    # candidate fail inside preprocessing.
    useful_features: list[dict[str, Any]] = []
    for meta in feature_meta:
        name = meta["name"]
        if bool(X[name].isna().all()):
            excluded.append(
                {
                    "name": name,
                    "label": meta.get("label") or label_column(name),
                    "reason": "No observed values after excluding rows with a missing target",
                }
            )
            continue
        useful_features.append(meta)
    if len(useful_features) != len(feature_meta):
        feature_meta = useful_features
        X = X[[meta["name"] for meta in feature_meta]]
    if not feature_meta:
        raise MLDataError(
            "No usable predictor columns remain after dropping rows with a missing target."
        )
    if len(X) < ML_MIN_ROWS:
        raise MLDataError(
            f"After removing rows with a missing target, only {len(X)} rows remain; at least {ML_MIN_ROWS} are needed."
        )
    return {
        "X": X,
        "y": y,
        "task": task,
        "target": target,
        "target_label": label_column(target),
        "features": feature_meta,
        "excluded": excluded,
        "classes": classes,
        "class_counts": class_counts,
        "rows_total": len(df),
        "rows_before_target_filter": rows_before,
        "rows_dropped_missing_target": int(rows_before - len(X)),
        "target_meta": target_meta,
    }


def _preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    numeric_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            (
                "onehot",
                OneHotEncoder(handle_unknown="ignore", max_categories=30, sparse_output=False),
            ),
        ]
    )
    return ColumnTransformer(
        [
            ("num", numeric_pipe, numeric_features),
            ("cat", categorical_pipe, categorical_features),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def _safe_float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _round(value: Any, digits: int = 6) -> float | None:
    f = _safe_float(value)
    return round(f, digits) if f is not None else None


def _classification_metrics(
    y_test: np.ndarray,
    y_pred: np.ndarray,
    proba: np.ndarray | None,
    classes: list[str],
    positive_idx: int | None,
) -> dict[str, Any]:
    n_classes = len(classes)
    n = int(len(y_test))
    accuracy = float(accuracy_score(y_test, y_pred))
    balanced = float(balanced_accuracy_score(y_test, y_pred))
    result: dict[str, Any] = {
        "accuracy": _round(accuracy),
        "balanced_accuracy": _round(balanced),
        "n_test": n,
    }
    try:
        result["mcc"] = _round(matthews_corrcoef(y_test, y_pred))
        result["cohen_kappa"] = _round(cohen_kappa_score(y_test, y_pred))
    except Exception:
        pass
    labels_all = list(range(n_classes))
    if n_classes == 2:
        pos = int(positive_idx if positive_idx is not None else 1)
        y_bin = (y_test == pos).astype(int)
        pred_bin = (y_pred == pos).astype(int)
        p_pos, r_pos, f1_pos, _ = precision_recall_fscore_support(
            y_bin, pred_bin, average="binary", zero_division=0
        )
        p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
            y_test, y_pred, labels=labels_all, average="macro", zero_division=0
        )
        p_w, r_w, f1_w, _ = precision_recall_fscore_support(
            y_test, y_pred, labels=labels_all, average="weighted", zero_division=0
        )
        result.update(
            {
                "precision": _round(p_pos),
                "recall": _round(r_pos),
                "f1": _round(f1_pos),
                "precision_macro": _round(p_macro),
                "recall_macro": _round(r_macro),
                "f1_macro": _round(f1_macro),
                "precision_weighted": _round(p_w),
                "recall_weighted": _round(r_w),
                "f1_weighted": _round(f1_w),
            }
        )
        try:
            tn, fp, fn, tp = confusion_matrix(y_test, y_pred, labels=labels_all).ravel()
            if tn + fp > 0:
                result["specificity"] = _round(tn / (tn + fp))
            if tn + fn > 0:
                result["negative_predictive_value"] = _round(tn / (tn + fn))
        except Exception:
            pass
        if proba is not None:
            try:
                result["roc_auc"] = _round(roc_auc_score(y_bin, proba[:, pos]))
                result["roc_auc_macro"] = _round(roc_auc_score(y_test, proba, multi_class="ovr", average="macro", labels=labels_all))
                result["roc_auc_weighted"] = _round(roc_auc_score(y_test, proba, multi_class="ovr", average="weighted", labels=labels_all))
            except Exception:
                pass
            try:
                result["average_precision"] = _round(average_precision_score(y_bin, proba[:, pos]))
                result["log_loss"] = _round(log_loss(y_test, np.clip(proba, 1e-15, 1 - 1e-15), labels=labels_all))
                result["brier"] = _round(brier_score_loss(y_bin, proba[:, pos]))
            except Exception:
                pass
        result["metric_scope"] = "positive class"
    else:
        p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(
            y_test, y_pred, labels=labels_all, average="macro", zero_division=0
        )
        p_w, r_w, f1_w, _ = precision_recall_fscore_support(
            y_test, y_pred, labels=labels_all, average="weighted", zero_division=0
        )
        result.update(
            {
                "precision": _round(p_macro),
                "recall": _round(r_macro),
                "f1": _round(f1_macro),
                "precision_macro": _round(p_macro),
                "recall_macro": _round(r_macro),
                "f1_macro": _round(f1_macro),
                "precision_weighted": _round(p_w),
                "recall_weighted": _round(r_w),
                "f1_weighted": _round(f1_w),
            }
        )
        if proba is not None:
            try:
                result["roc_auc"] = _round(roc_auc_score(y_test, proba, multi_class="ovr", average="macro", labels=labels_all))
                result["roc_auc_macro"] = result["roc_auc"]
                result["roc_auc_weighted"] = _round(roc_auc_score(y_test, proba, multi_class="ovr", average="weighted", labels=labels_all))
            except Exception:
                pass
            try:
                result["log_loss"] = _round(log_loss(y_test, np.clip(proba, 1e-15, 1 - 1e-15), labels=labels_all))
            except Exception:
                pass
            try:
                y_binary = label_binarize(y_test, classes=labels_all)
                if y_binary.shape[1] == n_classes:
                    result["average_precision"] = _round(average_precision_score(y_binary, proba, average="macro"))
            except Exception:
                pass
        result["metric_scope"] = "macro average"
    return result


def _regression_metrics(y_test: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    y_test = np.asarray(y_test, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    residuals = y_test - y_pred
    non_zero = np.abs(y_test) > 1e-9
    mape = None
    if bool(np.all(non_zero)):
        mape = _round(100.0 * mean_absolute_percentage_error(y_test, y_pred))
    elif float(np.mean(non_zero)) >= 0.9:
        mape = _round(100.0 * mean_absolute_percentage_error(y_test[non_zero], y_pred[non_zero]))
    return {
        "r2": _round(r2_score(y_test, y_pred)),
        "rmse": _round(math.sqrt(mean_squared_error(y_test, y_pred))),
        "mae": _round(mean_absolute_error(y_test, y_pred)),
        "max_error": _round(max_error(y_test, y_pred)),
        "mape": mape,
        "median_ae": _round(median_absolute_error(y_test, y_pred)),
        "explained_variance": _round(explained_variance_score(y_test, y_pred)),
        "n_test": int(len(y_test)),
        "target_mean": _round(float(np.mean(y_test))),
        "target_std": _round(float(np.std(y_test, ddof=1))) if len(y_test) > 1 else None,
        "residual_mean": _round(float(np.mean(residuals))),
        "residual_std": _round(float(np.std(residuals, ddof=1))) if len(residuals) > 1 else None,
        "residual_p05": _round(float(np.quantile(residuals, 0.05))),
        "residual_p95": _round(float(np.quantile(residuals, 0.95))),
    }


def _score_summary(metrics: dict[str, Any], task: str) -> dict[str, Any]:
    if task == "classification":
        return {
            "accuracy": metrics.get("accuracy"),
            "balanced_accuracy": metrics.get("balanced_accuracy"),
            "roc_auc": metrics.get("roc_auc"),
            "f1": metrics.get("f1"),
        }
    return {"r2": metrics.get("r2"), "rmse": metrics.get("rmse"), "mae": metrics.get("mae")}


def _selection_scores(task: str, classes: list[str], folds: int, n_train: int) -> tuple[Any, str, str]:
    if task == "classification":
        scoring = "roc_auc" if len(classes) == 2 else "roc_auc_ovr"
        label = "Cross-validated ROC AUC" if len(classes) == 2 else "Cross-validated ROC AUC (one-vs-rest, macro)"
        cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=ML_RANDOM_STATE)
    else:
        scoring = "r2"
        label = "Cross-validated R²"
        cv = KFold(n_splits=folds, shuffle=True, random_state=ML_RANDOM_STATE)
    return cv, scoring, label


def _fit_and_compare(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: np.ndarray,
    y_test: np.ndarray,
    *,
    task: str,
    classes: list[str],
    positive_idx: int | None,
    model_ids: list[str],
    cv: Any,
    cv_scoring: str,
    numeric_features: list[str],
    categorical_features: list[str],
    n_rows: int,
    stop_after_success: int | None = None,
) -> tuple[list[dict[str, Any]], Any, str | None, list[dict[str, str]], Pipeline | None]:
    leaderboard: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    best_pipe: Pipeline | None = None
    best_key: tuple[float, float] | None = None
    best_id: str | None = None
    specs = MODEL_SPECS[task]
    for model_id in model_ids:
        if stop_after_success is not None and len(leaderboard) >= stop_after_success:
            break
        spec = specs.get(model_id)
        if spec is None or not _target_limits_ok(spec, n_rows):
            continue
        start = time.perf_counter()
        pipe = Pipeline(
            [
                ("prep", _preprocessor(numeric_features, categorical_features)),
                ("model", spec.builder()),
            ]
        )
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                cv_scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring=cv_scoring, n_jobs=1, error_score="raise")
                cv_scores = np.asarray(cv_scores, dtype=float)
                cv_mean = float(np.mean(cv_scores))
                cv_std = float(np.std(cv_scores, ddof=0))
                pipe.fit(X_train, y_train)
                y_pred = pipe.predict(X_test)
                if task == "classification":
                    proba = pipe.predict_proba(X_test) if hasattr(pipe, "predict_proba") else None
                    metrics = _classification_metrics(y_test, y_pred, proba, classes, positive_idx)
                else:
                    metrics = _regression_metrics(y_test, y_pred)
        except Exception as exc:  # some models need more data/classes than others
            reason = " ".join(str(exc).split())[:320] or type(exc).__name__
            failed.append({"id": spec.id, "name": spec.name, "reason": reason})
            logger.warning("Model %s (%s) failed for %s task: %s", spec.name, spec.id, task, reason)
            logger.debug("Candidate traceback", exc_info=True)
            continue
        elapsed = time.perf_counter() - start
        row = {
            "rank": 0,
            "id": spec.id,
            "name": spec.name,
            "family": spec.family,
            "cv_mean": _round(cv_mean),
            "cv_std": _round(cv_std),
            "cv_scores": [_round(float(score)) for score in cv_scores],
            "cv_min": _round(float(np.min(cv_scores))),
            "cv_max": _round(float(np.max(cv_scores))),
            "fit_seconds": _round(elapsed, 3),
            "test_metrics": _score_summary(metrics, task),
        }
        leaderboard.append(row)
        key = (cv_mean, -cv_std)
        if best_key is None or key > best_key:
            best_key = key
            best_id = spec.id
            best_pipe = pipe
    leaderboard.sort(key=lambda r: (r["cv_mean"] if r["cv_mean"] is not None else -float("inf"), -(r["cv_std"] or 0)), reverse=True)
    for rank, row in enumerate(leaderboard, start=1):
        row["rank"] = rank
    return leaderboard, cv.mean() if hasattr(cv, "mean") else None, best_id, failed, best_pipe


def _permutation_importance(
    pipe: Pipeline,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    *,
    task: str,
    n_classes: int,
    feature_meta: list[dict[str, str]],
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Original-feature permutation importance on the hold-out test set."""
    imp_X = X_test
    imp_y = y_test
    if len(imp_X) > 1500:
        if task == "classification":
            try:
                imp_X, _, imp_y, _ = train_test_split(
                    imp_X, imp_y, train_size=1500, random_state=ML_RANDOM_STATE, stratify=imp_y
                )
            except Exception:
                idx = np.random.default_rng(ML_RANDOM_STATE).choice(len(imp_X), size=1500, replace=False)
                imp_X = imp_X.iloc[idx].reset_index(drop=True)
                imp_y = np.asarray(imp_y)[idx]
        else:
            idx = np.random.default_rng(ML_RANDOM_STATE).choice(len(imp_X), size=1500, replace=False)
            imp_X = imp_X.iloc[idx].reset_index(drop=True)
            imp_y = np.asarray(imp_y)[idx]
    scoring = "roc_auc" if (task == "classification" and n_classes == 2) else ("roc_auc_ovr" if task == "classification" else "r2")
    for attempt_scoring in (scoring, "f1_macro" if task == "classification" else "r2"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                result = permutation_importance(
                    pipe, imp_X, imp_y, scoring=attempt_scoring, n_repeats=5,
                    random_state=ML_RANDOM_STATE, n_jobs=1,
                )
            labels_by_name = {m["name"]: m["label"] for m in feature_meta}
            items = [
                {
                    "feature": str(name),
                    "label": labels_by_name.get(str(name), label_column(str(name))),
                    "importance_mean": _round(float(mean), 6),
                    "importance_std": _round(float(std), 6),
                }
                for name, mean, std in zip(imp_X.columns, result.importances_mean, result.importances_std)
            ]
            items.sort(key=lambda x: x["importance_mean"] if x["importance_mean"] is not None else -1e9, reverse=True)
            scoring_label = {
                "roc_auc": "ROC AUC",
                "roc_auc_ovr": "ROC AUC (one-vs-rest)",
                "r2": "R²",
                "f1_macro": "macro F1",
            }.get(attempt_scoring, attempt_scoring)
            note = None if attempt_scoring == scoring else f"Permutation importance used {scoring_label} because the primary metric was unavailable."
            return items, scoring_label, note
        except Exception:
            continue
    return [], "unavailable", "Permutation importance could not be computed for this model."


def _metrics_cards(task: str, metrics: dict[str, Any], positive_label: str | None) -> list[dict[str, Any]]:
    if task == "classification":
        scope = f"Positive class: {positive_label}" if positive_label else "Macro average across classes"
        cards = [
            {"label": "Accuracy", "value": metrics.get("accuracy"), "format": "percent", "hint": "Held-out test set"},
            {"label": "ROC AUC", "value": metrics.get("roc_auc"), "format": "decimal3", "hint": scope},
            {"label": "F1 score", "value": metrics.get("f1"), "format": "decimal3", "hint": scope},
            {"label": "Balanced accuracy", "value": metrics.get("balanced_accuracy"), "format": "percent", "hint": "Mean recall across classes"},
        ]
        return cards
    return [
        {"label": "R²", "value": metrics.get("r2"), "format": "decimal3", "hint": "Variance explained on test set"},
        {"label": "RMSE", "value": metrics.get("rmse"), "format": "number", "hint": "Root mean squared error"},
        {"label": "MAE", "value": metrics.get("mae"), "format": "number", "hint": "Mean absolute error"},
        {"label": "MAPE", "value": metrics.get("mape"), "format": "percent_plain", "hint": "Mean absolute percentage error"},
    ]


def _narrative(
    *,
    task: str,
    target_label: str,
    best_name: str,
    n_models: int,
    metrics: dict[str, Any],
    cv_mean: float | None,
    cv_std: float | None,
    positive_label: str | None,
    class_counts: list[dict[str, Any]],
    sampled: bool,
    rows_used: int,
    rows_total: int,
    warnings_list: list[str],
) -> dict[str, Any]:
    if task == "classification":
        headline = f"A {best_name} model is best for predicting {target_label}"
        cv_text = f"{cv_mean:.3f}" + (f" ± {cv_std:.3f}" if cv_std is not None else "") if cv_mean is not None else "not available"
        pos_text = f" using '{positive_label}' as the positive class" if positive_label else ""
        summary = (
            f"Lumen compared {n_models} classifier{'s' if n_models != 1 else ''} on {rows_used:,} records and selected "
            f"{best_name} by cross-validated ROC AUC ({cv_text}). On the held-out test set it reached "
            f"{float(metrics.get('accuracy') or 0) * 100:.1f}% accuracy, ROC AUC {float(metrics.get('roc_auc') or 0):.3f}, "
            f"and F1 {float(metrics.get('f1') or 0):.3f}{pos_text}. The task was treated as classification for "
            f"{target_label} ({len(class_counts)} classes)."
        )
        caveats = [
            "This is a predictive model, not evidence that any feature causes the target. Associations can reflect confounding or leakage.",
            "Model selection used cross-validation on the training split only. The held-out test metrics come from one random split and will vary with a different split, especially on small datasets.",
            "Predictions are only valid for records similar to the data used here; validate on an independent sample before deployment.",
        ]
        if positive_label:
            caveats.append(f"Precision, recall, F1 and ROC AUC describe the '{positive_label}' class; accuracy and balanced accuracy summarize all classes.")
        next_steps = [
            "Validate the chosen model on data collected later or from a different setting; the test score here is an internal estimate.",
            "Review the permutation-importance chart and confirm that no predictor would be unavailable or known only after the outcome at prediction time.",
            "If the model will drive a yes/no decision, inspect calibration and choose a decision threshold that reflects the relative costs of false positives and false negatives.",
        ]
    else:
        headline = f"{best_name} best predicts {target_label}"
        cv_text = f"{cv_mean:.3f}" + (f" ± {cv_std:.3f}" if cv_std is not None else "") if cv_mean is not None else "not available"
        mape = metrics.get("mape")
        mape_text = f", and MAPE {float(mape):.1f}%" if mape is not None else ""
        summary = (
            f"Lumen compared {n_models} regressor{'s' if n_models != 1 else ''} on {rows_used:,} records and selected "
            f"{best_name} by cross-validated R² ({cv_text}). On the held-out test set it achieved R² "
            f"{float(metrics.get('r2') or 0):.3f}, RMSE {float(metrics.get('rmse') or 0):.3g}, MAE {float(metrics.get('mae') or 0):.3g}{mape_text} "
            f"for {target_label}."
        )
        caveats = [
            "This is a predictive model, not evidence that any feature causes the target. Associations can reflect confounding or leakage.",
            "Model selection used cross-validation on the training split only. The held-out test metrics come from one random split and will vary with a different split, especially on small datasets.",
            "Predictions are only valid for records similar to the data used here; validate on an independent sample before deployment.",
        ]
        next_steps = [
            "Validate the chosen model on data collected later or from a different setting; the test score here is an internal estimate.",
            "Review the residual plot for systematic bias (for example, predictions that are consistently too low at high target values).",
            "Confirm that no predictor would be unavailable at prediction time and that the target was measured with the same definition as in future use.",
        ]
    if sampled:
        caveats.append(
            f"The dataset was larger than the {ML_MAX_ROWS:,}-row modelling limit; the comparison used a representative sample of {rows_used:,} of {rows_total:,} rows."
        )
    if any("failed" in w.lower() for w in warnings_list):
        caveats.append("One or more candidate models could not be fitted on this dataset; see the notes for details.")
    return {"headline": headline, "summary": summary, "caveats": caveats, "next_steps": next_steps}


def _chart_public(entry: dict[str, Any], report_id: str) -> dict[str, Any]:
    return {
        **entry,
        "url": f"/api/reports/{report_id}/charts/{entry['file']}",
    }


def train_ml_workflow(
    df: pd.DataFrame,
    target: str,
    *,
    task_requested: str = "auto",
    positive_class: str | None = None,
    charts_dir: Path,
    model_dir: Path,
    report_id: str,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Plan, train, compare, evaluate and package the ML workflow."""
    from .ml_planner import plan_ml_workflow
    from .ml_charts import render_ml_charts

    if profile is None:
        profile = profile_dataframe(df, include_candidates=False)
    plan = plan_ml_workflow(
        df, target, task_requested=task_requested, positive_class=positive_class, profile=profile
    )
    task = plan["task"]
    prepared = prepare_ml_data(df, target, task, profile=profile)
    X_all: pd.DataFrame = prepared["X"]
    y_all: pd.Series = prepared["y"]
    rows_available = int(len(X_all))
    sampled = False
    sample_note = None
    if rows_available > ML_MAX_ROWS:
        sampled = True
        if task == "classification":
            try:
                X_sample, _, y_sample, _ = train_test_split(
                    X_all, y_all, train_size=ML_MAX_ROWS, random_state=ML_RANDOM_STATE, stratify=y_all
                )
            except Exception as exc:
                raise MLDataError("The dataset is too imbalanced to draw a representative modelling sample.") from exc
            X_all, y_all = X_sample.reset_index(drop=True), y_sample.reset_index(drop=True)
        else:
            chosen = np.random.default_rng(ML_RANDOM_STATE).choice(rows_available, size=ML_MAX_ROWS, replace=False)
            X_all = X_all.iloc[np.sort(chosen)].reset_index(drop=True)
            y_all = y_all.iloc[np.sort(chosen)].reset_index(drop=True)
        sample_note = f"Modelling used a random sample of {ML_MAX_ROWS:,} of {rows_available:,} eligible rows."
    rows_used = int(len(X_all))
    features = prepared["features"]
    numeric_features = [f["name"] for f in features if f["kind"] == "numeric"]
    categorical_features = [f["name"] for f in features if f["kind"] == "categorical"]
    classes = prepared["classes"]
    n_classes = len(classes) if task == "classification" else 0

    # ---- Train / test split -------------------------------------------------
    if task == "classification":
        test_frac = max(ML_TEST_SIZE, min(0.4, 1.5 * n_classes / max(rows_used, 1)))
        try:
            X_train, X_test, y_train_labels, y_test_labels = train_test_split(
                X_all, y_all, test_size=test_frac, random_state=ML_RANDOM_STATE, stratify=y_all
            )
        except Exception as exc:
            raise MLDataError(
                "The target classes are too small or imbalanced for a reliable stratified train/test split. "
                "Aim for at least several examples of every class."
            ) from exc
        class_to_idx = {c: i for i, c in enumerate(classes)}
        y_train = y_train_labels.map(class_to_idx).to_numpy(dtype=int)
        y_test = y_test_labels.map(class_to_idx).to_numpy(dtype=int)
        train_present = set(y_train.tolist())
        test_present = set(y_test.tolist())
        if len(train_present) < n_classes or len(test_present) < n_classes:
            raise MLDataError(
                "The target classes are too rare for a reliable train/test split. Aim for more examples of every class."
            )
        min_train_class = int(pd.Series(y_train).value_counts().min())
        if min_train_class < 2:
            raise MLDataError(
                "At least two training examples per class are needed after the train/test split; "
                "the target is too imbalanced or too small for reliable model comparison."
            )
        cv_folds = max(2, min(5, min_train_class))
        positive_label = plan.get("positive_class")
        positive_idx = None
        if n_classes == 2:
            if positive_label not in class_to_idx:
                positive_label = classes[1]
            positive_idx = class_to_idx[positive_label]
        else:
            positive_label = None
        y_train_fit = y_train
        y_test_fit = y_test
        cv, cv_scoring, cv_label = _selection_scores(task, classes, cv_folds, len(X_train))
        selection_metric_key = cv_scoring
    else:
        test_frac = ML_TEST_SIZE
        X_train, X_test, y_train_fit, y_test_fit = train_test_split(
            X_all, y_all, test_size=test_frac, random_state=ML_RANDOM_STATE
        )
        y_train_fit = np.asarray(y_train_fit, dtype=float)
        y_test_fit = np.asarray(y_test_fit, dtype=float)
        cv_folds = max(2, min(5, len(X_train) // 10))
        positive_label = None
        positive_idx = None
        cv, cv_scoring, cv_label = _selection_scores(task, [], cv_folds, len(X_train))
        selection_metric_key = cv_scoring
    X_train = X_train.reset_index(drop=True)
    X_test = X_test.reset_index(drop=True)
    if len(X_test) < 2:
        raise MLDataError("The held-out test set is too small; please provide more data.")

    # ---- Model comparison ---------------------------------------------------
    model_ids = list(plan.get("models") or [])
    allowed_list = available_model_ids(task, rows_used)
    allowed_ids = set(allowed_list)
    model_ids = [mid for mid in model_ids if mid in allowed_ids]
    if len(model_ids) < min(4, len(allowed_ids)):
        for mid in default_model_ids(task, rows_used):
            if mid not in model_ids:
                model_ids.append(mid)
            if len(model_ids) >= min(8, len(allowed_ids)):
                break
    if not model_ids:
        raise MLDataError("No suitable model families are available for this task.")
    model_ids = model_ids[:ML_MAX_MODELS]
    primary_ids = list(model_ids)
    # If a planned candidate fails, continue into the remaining validated
    # catalog until the planned number of successful candidates is reached.
    backup_ids = [mid for mid in allowed_list if mid not in primary_ids]
    desired_success = min(len(primary_ids), len(allowed_list))

    started_training = time.perf_counter()
    leaderboard, _, best_id, failed_models, best_pipe = _fit_and_compare(
        X_train, X_test, y_train_fit, y_test_fit,
        task=task, classes=classes, positive_idx=positive_idx,
        model_ids=primary_ids + backup_ids, cv=cv, cv_scoring=cv_scoring,
        numeric_features=numeric_features, categorical_features=categorical_features, n_rows=rows_used,
        stop_after_success=desired_success,
    )
    train_seconds = time.perf_counter() - started_training
    warnings_list: list[str] = list(plan.get("validation_notes") or [])
    if sample_note:
        warnings_list.append(sample_note)
    backup_models_used = [
        {"id": item["id"], "name": item["name"]}
        for item in [*leaderboard, *failed_models]
        if item["id"] not in primary_ids
    ]
    if backup_models_used:
        warnings_list.append(
            "The planned shortlist could not be evaluated in full; Lumen automatically tried backup models "
            "from the same validated catalog: " + ", ".join(item["name"] for item in backup_models_used) + "."
        )
    for failed in failed_models:
        warnings_list.append(f"{failed['name']} could not be fitted on this dataset ({failed['reason']}).")
    extra_excluded = list(prepared["excluded"])
    if best_id is None or best_pipe is None or not leaderboard:
        reason_parts: list[str] = []
        seen_reasons: set[str] = set()
        for failed in failed_models:
            if failed["reason"] in seen_reasons:
                continue
            seen_reasons.add(failed["reason"])
            reason_parts.append(f"{failed['name']}: {failed['reason']}")
            if len(reason_parts) >= 3:
                break
        attempted_count = len(leaderboard) + len(failed_models)
        reasons_text = (" " + "; ".join(reason_parts) + ".") if reason_parts else ""
        raise MLDataError(
            f"None of the {attempted_count} candidate models could be trained on this dataset"
            + (", including backup candidates." if backup_models_used else ".")
            + reasons_text
            + " This usually points to an unusable predictor column or a target with too few examples per class."
        )
    best_spec = MODEL_SPECS[task][best_id]
    best_row = next(row for row in leaderboard if row["id"] == best_id)
    best_cv_mean, best_cv_std = best_row["cv_mean"], best_row["cv_std"]

    # ---- Final evaluation on the untouched test set ------------------------
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        y_pred = best_pipe.predict(X_test)
        proba = best_pipe.predict_proba(X_test) if (task == "classification" and hasattr(best_pipe, "predict_proba")) else None
        if task == "classification":
            best_metrics = _classification_metrics(y_test_fit, y_pred, proba, classes, positive_idx)
            class_labels = classes
            cm = confusion_matrix(y_test_fit, y_pred, labels=list(range(n_classes)))
            p, r, f1s, support = precision_recall_fscore_support(
                y_test_fit, y_pred, labels=list(range(n_classes)), zero_division=0
            )
            per_class = []
            for i, label in enumerate(class_labels):
                auc_i = None
                if proba is not None:
                    try:
                        auc_i = _round(roc_auc_score((y_test_fit == i).astype(int), proba[:, i]))
                    except Exception:
                        auc_i = None
                per_class.append(
                    {
                        "label": label,
                        "precision": _round(p[i]),
                        "recall": _round(r[i]),
                        "f1": _round(f1s[i]),
                        "support": int(support[i]),
                        "roc_auc": auc_i,
                    }
                )
            best_metrics["confusion_matrix"] = {
                "labels": class_labels,
                "matrix": [[int(v) for v in row] for row in cm],
            }
            best_metrics["per_class"] = per_class
            best_metrics["positive_class"] = positive_label
        else:
            best_metrics = _regression_metrics(y_test_fit, y_pred)
            positive_label = None
        # Also score the fitted winner on the training split to show the
        # train-vs-held-out gap. This is descriptive only and never used to
        # choose the winner.
        train_pred = best_pipe.predict(X_train)
        train_proba = (
            best_pipe.predict_proba(X_train)
            if (task == "classification" and hasattr(best_pipe, "predict_proba"))
            else None
        )
        if task == "classification":
            train_metrics = _classification_metrics(y_train_fit, train_pred, train_proba, classes, positive_idx)
        else:
            train_metrics = _regression_metrics(y_train_fit, train_pred)
    # Attach test summary to the winning leaderboard row.
    best_row["test_metrics"] = _score_summary(best_metrics, task)
    best_row["train_metrics"] = _score_summary(train_metrics, task)

    # ---- Permutation importance --------------------------------------------
    importance_items, importance_metric, importance_note = _permutation_importance(
        best_pipe, X_test, y_test_fit,
        task=task, n_classes=n_classes, feature_meta=features,
    )
    if importance_note:
        warnings_list.append(importance_note)

    # ---- Charts data --------------------------------------------------------
    chart_data = {
        "task": task,
        "target_label": prepared["target_label"],
        "best_model": best_spec.name,
        "leaderboard": leaderboard,
        "selection_metric_label": cv_label,
        "test_metric_label": "ROC AUC" if task == "classification" else "R²",
        "selection_scoring": cv_scoring,
        "y_test": y_test_fit,
        "y_pred": y_pred,
        "classes": classes,
        "positive_label": positive_label,
        "positive_idx": positive_idx,
        "proba": proba,
        "confusion": best_metrics.get("confusion_matrix") if task == "classification" else None,
        "importance": importance_items,
        "importance_metric": importance_metric,
        "test_metrics": best_metrics,
    }
    generated_charts = render_ml_charts(chart_data, charts_dir)
    chart_entries = [_chart_public(c, report_id) for c in generated_charts]
    if not chart_entries:
        warnings_list.append("Model charts could not be rendered; the metrics and leaderboard are unaffected.")

    # ---- Save best model artifact ------------------------------------------
    model_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = model_dir / "best_model.joblib"
    artifact_payload = {
        "pipeline": best_pipe,
        "target": target,
        "task": task,
        "feature_columns": [f["name"] for f in features],
        "feature_metadata": features,
        "classes": classes,
        "positive_class": positive_label,
        "lumen_version": "1.3.0",
    }
    joblib.dump(artifact_payload, artifact_path, compress=3)
    artifact_size = int(artifact_path.stat().st_size)

    selection_metric = {
        "key": selection_metric_key,
        "label": cv_label,
        "direction": "higher",
    }
    cards = _metrics_cards(task, best_metrics, positive_label)
    narrative = _narrative(
        task=task,
        target_label=prepared["target_label"],
        best_name=best_spec.name,
        n_models=len(leaderboard),
        metrics=best_metrics,
        cv_mean=best_cv_mean,
        cv_std=best_cv_std,
        positive_label=positive_label,
        class_counts=prepared["class_counts"],
        sampled=sampled,
        rows_used=rows_used,
        rows_total=rows_available,
        warnings_list=warnings_list,
    )
    ml_result: dict[str, Any] = {
        "enabled": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target": target,
        "target_label": prepared["target_label"],
        "task": task,
        "task_label": task_label(task),
        "task_source": plan.get("task_source"),
        "task_requested": plan.get("task_requested"),
        "task_reason": plan.get("task_reason"),
        "positive_class": positive_label,
        "positive_class_source": plan.get("positive_class_source"),
        "planner": plan.get("planner"),
        "models_source": plan.get("models_source"),
        "planned_models": primary_ids,
        "backup_models_used": backup_models_used,
        "failed_models": failed_models,
        "validation_notes": list(plan.get("validation_notes") or []),
        "selection_metric": selection_metric,
        "dataset": {
            "rows_total": prepared["rows_total"],
            "rows_used": rows_used,
            "rows_available": rows_available,
            "rows_dropped_missing_target": prepared["rows_dropped_missing_target"],
            "sampled": sampled,
            "n_train": int(len(X_train)),
            "n_test": int(len(X_test)),
            "n_features": len(features),
            "n_categorical_features": len(categorical_features),
            "n_numeric_features": len(numeric_features),
            "class_counts": prepared["class_counts"],
            "test_size": round(float(test_frac), 3),
            "cv_folds": cv_folds,
            "random_state": ML_RANDOM_STATE,
        },
        "features": features,
        "excluded_features": extra_excluded,
        "best_model": {
            "id": best_spec.id,
            "name": best_spec.name,
            "family": best_spec.family,
            "cv_mean": best_cv_mean,
            "cv_std": best_cv_std,
            "fit_seconds": next((r["fit_seconds"] for r in leaderboard if r["id"] == best_id), None),
            "test_metrics": _score_summary(best_metrics, task),
            "train_metrics": _score_summary(train_metrics, task),
        },
        "leaderboard": leaderboard,
        "metrics": best_metrics,
        "train_metrics": train_metrics,
        "metrics_cards": cards,
        "feature_importance": {
            "method": "Permutation importance on the held-out test set",
            "metric": importance_metric,
            "items": importance_items,
        },
        "charts": chart_entries,
        "narrative": narrative,
        "warnings": warnings_list,
        "training_seconds": _round(train_seconds, 2),
        "model_file": {
            "name": f"Lumen_{best_id}_{target}.joblib",
            "file": "models/best_model.joblib",
            "url": f"/api/reports/{report_id}/model.joblib",
            "size_bytes": artifact_size,
            "format": "joblib (scikit-learn pipeline)",
        },
        "model_report_url": f"/api/reports/{report_id}/model-report.pdf",
        "model_report_available": False,
        "how_to_use": {
            "artifact": "joblib pipeline containing preprocessing and the fitted model",
            "features": [f["name"] for f in features],
            "classes": classes,
            "positive_class": positive_label,
            "target": target,
            "task": task,
            "warning": "Only load this joblib file if you trust where it came from; pickle-based files can execute code.",
        },
    }
    return ml_result


# ---------------------------------------------------------------------------
# Interactive "try the model" helpers
# ---------------------------------------------------------------------------


def _plain_scalar(value: Any) -> Any:
    """Convert a pandas/numpy scalar to a JSON-friendly Python value."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (str, bool, int, float)):
        return value
    return str(value)


def _input_is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (float, np.floating)):
        return not math.isfinite(float(value))
    return False


def build_model_try_fields(X: pd.DataFrame, features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Describe the inputs needed to use a fitted pipeline.

    Numeric fields are prefilled with their median, categorical fields with the
    most common level. These defaults describe the scored population; they are
    only suggestions and the pipeline's own imputers still handle blank values.
    """
    fields: list[dict[str, Any]] = []
    for meta in features:
        name = meta["name"]
        label = meta.get("label") or label_column(name)
        column = X[name]
        if meta.get("kind") == "numeric":
            values = pd.to_numeric(column, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            field: dict[str, Any] = {"name": name, "label": label, "kind": "numeric"}
            if not values.empty:
                median = _safe_float(float(values.median()))
                field.update(
                    {
                        "default": median,
                        "median": median,
                        "min": _safe_float(float(values.min())),
                        "max": _safe_float(float(values.max())),
                        "n": int(values.size),
                    }
                )
            fields.append(field)
        else:
            counts: dict[str, int] = {}
            for value in column.dropna().tolist():
                text = _label_value(value)
                if text == "":
                    continue
                counts[text] = counts.get(text, 0) + 1
            options = [
                {"label": key, "count": int(count)}
                for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            ]
            fields.append(
                {
                    "name": name,
                    "label": label,
                    "kind": "categorical",
                    "default": options[0]["label"] if options else None,
                    "options": options,
                }
            )
    return fields


def predict_try_record(
    pipeline: Any,
    X_reference: pd.DataFrame,
    features: list[dict[str, Any]],
    values: dict[str, Any] | None,
    *,
    task: str,
    classes: list[str],
    positive_class: str | None = None,
) -> dict[str, Any]:
    """Validate a single record and run it through the saved fitted pipeline.

    The pipeline includes all preprocessing, so raw feature values (not
    pre-scaled or one-hot encoded values) are expected here.
    """
    if not isinstance(values, dict):
        raise MLDataError("Provide the feature values as a JSON object.")
    provided = {str(key): value for key, value in values.items()}
    feature_names = [meta["name"] for meta in features]
    unknown = sorted(set(provided) - set(feature_names))
    if unknown:
        listed = ", ".join(repr(name) for name in unknown[:5])
        raise MLDataError(
            f"Unknown model input field{'s' if len(unknown) != 1 else ''}: {listed}. "
            "Enter values only for the model's feature fields."
        )

    record: dict[str, Any] = {}
    missing: list[str] = []
    outside_range: list[str] = []
    for meta in features:
        name = meta["name"]
        label = meta.get("label") or label_column(name)
        value = provided.get(name)
        if _input_is_blank(value):
            record[name] = np.nan
            missing.append(label)
            continue
        if meta.get("kind") == "numeric":
            if isinstance(value, bool):
                raise MLDataError(f"'{label}' must be a number.")
            try:
                number = float(value) if isinstance(value, (int, float, np.integer, np.floating)) else float(str(value).strip())
            except (TypeError, ValueError):
                raise MLDataError(f"'{label}' must be a number.") from None
            if not math.isfinite(number):
                raise MLDataError(f"'{label}' must be a finite number.")
            reference = pd.to_numeric(X_reference[name], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
            if not reference.empty and (number < float(reference.min()) or number > float(reference.max())):
                outside_range.append(label)
            record[name] = number
            continue

        # Categorical: match a level seen when the model was trained, then send
        # the original typed value (string, bool, number) to the pipeline.
        raw_by_label: dict[str, Any] = {}
        for candidate in X_reference[name].dropna().unique().tolist():
            candidate_label = _label_value(candidate)
            if candidate_label and candidate_label not in raw_by_label:
                raw_by_label[candidate_label] = _plain_scalar(candidate)
        text = _label_value(value)
        if text not in raw_by_label:
            choices = list(raw_by_label)
            shown = ", ".join(choices[:8]) + ("…" if len(choices) > 8 else "")
            raise MLDataError(f"'{label}' must be one of: {shown}.")
        record[name] = raw_by_label[text]

    # Preserve column dtypes seen during training: float64 for numeric features
    # and object for categorical features. This matters for an all-blank column.
    row = pd.DataFrame(
        {
            meta["name"]: pd.Series(
                [record[meta["name"]]],
                dtype="float64" if meta.get("kind") == "numeric" else "object",
            )
            for meta in features
        }
    )

    base = {"task": task, "missing_inputs": missing, "outside_training_range": outside_range}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            raw_prediction = np.asarray(pipeline.predict(row)).reshape(-1)
    except Exception as exc:  # defensive: a valid but unusual record can still upset a model
        logger.warning("Saved model could not make a prediction: %s", exc)
        raise MLDataError(
            "The saved model could not produce a prediction for these values. Check the inputs and try again."
        ) from exc
    if raw_prediction.size == 0:
        raise MLDataError("The saved model returned no prediction.")

    if task == "classification":
        try:
            class_index = int(raw_prediction[0])
        except (TypeError, ValueError, OverflowError):
            raise MLDataError("The saved model returned an unrecognised prediction.") from None
        if not 0 <= class_index < len(classes):
            raise MLDataError("The saved model returned an unrecognised class.")
        predicted = classes[class_index]
        probabilities: list[dict[str, Any]] = []
        if hasattr(pipeline, "predict_proba"):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    raw_proba = np.asarray(pipeline.predict_proba(row)).reshape(1, -1)[0]
            except Exception as exc:
                logger.warning("Saved model probabilities could not be computed: %s", exc)
                raw_proba = np.asarray([])
            if raw_proba.size == len(classes):
                for label, probability in zip(classes, raw_proba):
                    p = float(probability)
                    p = min(1.0, max(0.0, p)) if math.isfinite(p) else 0.0
                    probabilities.append({"label": label, "probability": round(p, 6)})
                probabilities.sort(key=lambda item: (-item["probability"], item["label"]))
        by_label = {item["label"]: item["probability"] for item in probabilities}
        positive = positive_class if positive_class in classes else None
        result = {
            **base,
            "prediction": predicted,
            "predicted_class": predicted,
            "predicted_probability": by_label.get(predicted),
            "probabilities": probabilities,
            "positive_class": positive,
            "positive_probability": by_label.get(positive) if positive else None,
        }
        return result

    if raw_prediction.dtype == object:
        try:
            value = float(raw_prediction[0])
        except (TypeError, ValueError):
            raise MLDataError("The saved model returned a non-numeric prediction.") from None
    else:
        value = float(raw_prediction[0])
    if not math.isfinite(value):
        raise MLDataError(
            "The saved model returned a non-finite prediction for these values. Try inputs closer to the observed data."
        )
    return {
        **base,
        "prediction": round(value, 6),
        "predicted_value": round(value, 6),
    }
