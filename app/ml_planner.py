"""Ollama-backed workflow planner for the tabular ML feature."""

from __future__ import annotations

import json
import time
from typing import Any

import pandas as pd

from .llm import LLMError, _http_json, choose_model, ollama_status
from .ml_engine import (
    DEFAULT_ORDER,
    MODEL_SPECS,
    MLDataError,
    ML_MAX_MODELS,
    ML_MIN_CLASS_COUNT,
    available_model_ids,
    default_model_ids,
    model_catalog_for_prompt,
    target_capabilities,
    task_label,
)


ML_SYSTEM_PROMPT = """You are Lumen's predictive-modelling planner for ordinary tabular data. You choose the machine-learning task, the positive class for binary classification when relevant, and a diverse shortlist of model families from the supplied catalog. You never compute metrics or invent results.

Task rules:
- classification: the target is categorical, boolean, or an integer-coded class label with 2–12 classes. Use it when values are categories or low-cardinality integer codes.
- regression: the target is continuous numeric with at least 8 distinct values. Use it for quantities such as blood pressure, price, yield, or score.
- If user_requested_task is "classification" or "regression", you MUST respect it. Otherwise choose the task supported by target_capabilities that best fits the target's meaning.
- For binary classification, positive_class must be exactly one of the listed class values. Prefer the clinically or practically meaningful event (for example "Yes", "adverse", "disease", "default", "fraud") when that is clear; otherwise choose the minority class. Use an empty string for regression or multiclass tasks. Never invent a class.

Model-shortlist rules:
- Choose between 5 and 8 DISTINCT model ids from the catalog for the chosen task. Only ids listed under that task's catalog are allowed.
- Cover several model families: include at least one tree ensemble or gradient-boosting model and at least two other distinct families when available. Do not choose only linear models.
- Prefer Logistic Regression / Linear or Ridge for linear or high-dimensional patterns; tree ensembles and boosting for nonlinearity and interactions; SVM, KNN, or MLP when the dataset is small/medium and you want a different inductive bias. Use the notes in the catalog to respect row limits.
- Models are compared by cross-validated ROC AUC for classification and cross-validated R² for regression. Do not claim performance.

Return only the JSON object required by the schema. In "rationale", give one concise sentence explaining why this task and shortlist suit the dataset."""


def _schema_enum() -> list[str]:
    ids: list[str] = []
    for task in ("classification", "regression"):
        for mid in MODEL_SPECS[task]:
            if mid not in ids:
                ids.append(mid)
    return ids


def ml_plan_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "task": {"type": "string", "enum": ["classification", "regression"]},
            "task_reason": {"type": "string"},
            "positive_class": {"type": "string"},
            "models": {
                "type": "array",
                "minItems": 5,
                "maxItems": 8,
                "items": {"type": "string", "enum": _schema_enum()},
            },
            "rationale": {"type": "string"},
        },
        "required": ["task", "task_reason", "positive_class", "models", "rationale"],
        "additionalProperties": False,
    }


def _compact_payload(
    df: pd.DataFrame,
    target: str,
    caps: dict[str, Any],
    task_requested: str,
    positive_class: str | None,
    profile: dict[str, Any],
) -> dict[str, Any]:
    cols = []
    for c in profile["columns"]:
        item: dict[str, Any] = {
            "name": c["name"],
            "kind": c["kind"],
            "missing_pct": c.get("missing_pct", 0),
            "unique": c.get("unique", 0),
        }
        if c.get("levels"):
            item["levels"] = [lv["value"] for lv in c["levels"][:8]]
        cols.append(item)
    return {
        "target": target,
        "target_capabilities": {
            "eligible_tasks": caps.get("eligible_tasks", []),
            "suggested_task": caps.get("suggested_task"),
            "classes": caps.get("classes", []),
            "class_counts": caps.get("class_counts", []),
            "reason": caps.get("reason", ""),
        },
        "user_requested_task": task_requested,
        "user_requested_positive_class": positive_class or "",
        "rows": int(len(df)),
        "columns": cols[:60],
        "models_by_task": model_catalog_for_prompt(len(df)),
        "available_models_by_task": {
            task: available_model_ids(task, len(df)) for task in ("classification", "regression")
        },
        "task_count": 2 if len(caps.get("eligible_tasks", [])) > 1 else len(caps.get("eligible_tasks", [])),
        "min_examples_per_class": ML_MIN_CLASS_COUNT,
    }


def _chat_ml(model: str, payload: dict[str, Any], *, use_schema: bool = True) -> str:
    messages = [
        {"role": "system", "content": ML_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Tabular machine-learning planning context:\n"
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            + "\n\nReturn the plan as JSON.",
        },
    ]
    request: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "format": ml_plan_schema() if use_schema else "json",
        "options": {
            "temperature": 0,
            "top_p": 0.8,
            "seed": 7,
            "num_ctx": 8192,
            "num_predict": 900,
        },
        "keep_alive": "10m",
        "think": False,
    }
    try:
        data = _http_json("/api/chat", request, timeout=240.0)
    except LLMError as exc:
        message = str(exc).lower()
        if "think" in message and any(word in message for word in ("support", "unknown", "invalid")):
            request.pop("think", None)
            data = _http_json("/api/chat", request, timeout=240.0)
        elif any(word in message for word in ("format", "schema", "grammar")):
            request["format"] = "json"
            data = _http_json("/api/chat", request, timeout=240.0)
        else:
            raise
    content = (data.get("message") or {}).get("content")
    if not isinstance(content, str) or not content.strip():
        raise LLMError("Ollama returned an empty ML planning response.")
    return content.strip()


def _parse_json(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError("The ML planner's response was not valid JSON.") from exc
    if not isinstance(obj, dict):
        raise LLMError("The ML planner's response was not a JSON object.")
    return obj


_MODEL_ALIASES = {
    "logistic": "logistic_regression",
    "logreg": "logistic_regression",
    "randomforest": "random_forest",
    "random_forest_classifier": "random_forest",
    "random_forest_regressor": "random_forest",
    "extratrees": "extra_trees",
    "extra_trees_classifier": "extra_trees",
    "extra_trees_regressor": "extra_trees",
    "hgb": "hist_gradient_boosting",
    "hist_gradient_boosting_classifier": "hist_gradient_boosting",
    "hist_gradient_boosting_regressor": "hist_gradient_boosting",
    "gbm": "gradient_boosting",
    "gradient_boosting_classifier": "gradient_boosting",
    "gradient_boosting_regressor": "gradient_boosting",
    "svm": "svc_rbf",
    "svc": "svc_rbf",
    "rbf_svc": "svc_rbf",
    "svr": "svr_rbf",
    "knn_classifier": "knn",
    "knn_regressor": "knn",
    "naive_bayes": "gaussian_nb",
    "gaussiannb": "gaussian_nb",
    "linear_discriminant_analysis": "lda",
    "neural_network": "mlp",
    "mlp_classifier": "mlp",
    "mlp_regressor": "mlp",
    "xgboost_classifier": "xgboost",
    "xgboost_regressor": "xgboost",
    "xgb": "xgboost",
    "lgbm": "lightgbm",
    "lightgbm_classifier": "lightgbm",
    "lightgbm_regressor": "lightgbm",
    "linear": "linear_regression",
    "ols": "linear_regression",
    "ridge_regression": "ridge",
    "lasso_regression": "lasso",
    "elasticnet": "elastic_net",
}


def _normalize_model_id(value: Any) -> str:
    text = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    return _MODEL_ALIASES.get(text, text)


def _validate_plan(
    raw: dict[str, Any] | None,
    *,
    df: pd.DataFrame,
    target: str,
    caps: dict[str, Any],
    task_requested: str,
    positive_class: str | None,
    model_name: str | None,
    used_llm: bool,
    latency_ms: int,
    status: dict[str, Any],
    error: str | None,
) -> dict[str, Any]:
    eligible: list[str] = list(caps.get("eligible_tasks") or [])
    notes: list[str] = []
    suggested_task = caps.get("suggested_task")
    if not eligible:
        raise MLDataError(f"'{target}' cannot be an ML target: {caps.get('reason') or 'unsupported target.'}")

    raw = raw or {}
    raw_task = str(raw.get("task") or "").strip().lower()
    if task_requested in {"classification", "regression"}:
        if task_requested not in eligible:
            raise MLDataError(
                f"'{target}' cannot be used for {task_requested}. {caps.get('reason') or 'The target does not support that task.'}"
            )
        task = task_requested
        task_source = "user"
        task_reason = f"You selected {task_label(task).lower()} for '{target}'."
    elif raw_task in eligible and used_llm:
        task = raw_task
        task_source = "ai"
        task_reason = str(raw.get("task_reason") or "").strip() or f"Local model selected {task_label(task).lower()} for '{target}'."
    else:
        task = str(suggested_task or eligible[0])
        task_source = "heuristic"
        task_reason = f"'{target}' has {caps.get('reason', 'a target type suited to ' + task_label(task).lower()).rstrip('.')}"
        if used_llm and raw_task and raw_task not in eligible:
            notes.append(f"The local model suggested {raw_task}, which is incompatible with the target; {task_label(task).lower()} was used instead.")
        task_reason = f"Target characteristics indicate {task_label(task).lower()}: {caps.get('reason', '').rstrip('.')}."
    task = str(task)

    # ---- model shortlist ----------------------------------------------------
    allowed = available_model_ids(task, len(df))
    allowed_set = set(allowed)
    ai_models: list[str] = []
    if used_llm and isinstance(raw.get("models"), list):
        rejected: list[str] = []
        for value in raw["models"]:
            mid = _normalize_model_id(value)
            if mid in allowed_set and mid not in ai_models:
                ai_models.append(mid)
            elif mid and mid not in allowed_set:
                rejected.append(mid)
        if rejected:
            notes.append("Ignored model ids not available for this task: " + ", ".join(rejected[:4]) + ".")
    models = list(ai_models)
    if used_llm and ai_models:
        min_needed = min(5, len(allowed))
        if len(models) < min_needed:
            for mid in default_model_ids(task, len(df)):
                if mid not in models:
                    models.append(mid)
                if len(models) >= min_needed:
                    break
            models_source = "ai+fallback"
            notes.append("Filled the shortlist with rule-based choices to guarantee at least five compared models.")
        else:
            models_source = "ai"
    else:
        models = default_model_ids(task, len(df))[:8]
        models_source = "rules"
        if used_llm:
            notes.append("The model response did not supply a usable shortlist; a diverse rule-based set of models was used.")
    models = [mid for mid in models if mid in allowed_set][:ML_MAX_MODELS]
    if len(models) < min(5, len(allowed)):
        for mid in default_model_ids(task, len(df)):
            if mid not in models:
                models.append(mid)
            if len(models) >= min(5, len(allowed)):
                break
        models_source = "ai+fallback" if used_llm and ai_models else "rules"
    if not models:
        raise MLDataError("No ML model families are available for this dataset.")

    # ---- positive class -----------------------------------------------------
    classes: list[str] = list(caps.get("classes") or [])
    positive_label: str | None = None
    positive_source: str | None = None
    if task == "classification" and len(classes) == 2:
        class_lookup = {c.casefold(): c for c in classes}
        if positive_class not in (None, ""):
            chosen = class_lookup.get(str(positive_class).strip().casefold())
            if chosen is None:
                raise MLDataError(
                    f"Positive class '{positive_class}' is not one of the target's classes: {', '.join(classes)}."
                )
            positive_label = chosen
            positive_source = "user"
        else:
            raw_positive = str(raw.get("positive_class") or "").strip()
            chosen = class_lookup.get(raw_positive.casefold()) if raw_positive else None
            if chosen is not None and used_llm:
                positive_label = chosen
                positive_source = "ai"
            else:
                default_positive = caps.get("suggested_positive_class") or classes[0]
                positive_label = class_lookup.get(str(default_positive).casefold(), classes[0])
                positive_source = "default"
                if raw_positive and used_llm:
                    notes.append(f"The model suggested an invalid positive class; '{positive_label}' was used instead.")
    elif positive_class not in (None, ""):
        notes.append("A positive class was supplied but is only used for binary classification; it was ignored.")

    overall_source = "rules"
    if used_llm:
        overall_source = "ollama+fallback" if (models_source != "ai" or task_source == "heuristic") else "ollama"
    planner = {
        "name": model_name if used_llm else None,
        "used_llm": bool(used_llm),
        "source": overall_source,
        "latency_ms": int(latency_ms),
        "error": error,
        "ollama_reachable": bool(status.get("reachable")),
    }
    return {
        "target": target,
        "task": task,
        "task_label": task_label(task),
        "task_requested": task_requested,
        "task_source": task_source,
        "task_reason": task_reason,
        "positive_class": positive_label,
        "positive_class_source": positive_source,
        "models": models,
        "models_source": models_source,
        "rationale": str(raw.get("rationale") or "").strip()[:600],
        "planner": planner,
        "validation_notes": notes[:8],
    }


def plan_ml_workflow(
    df: pd.DataFrame,
    target: str,
    *,
    task_requested: str = "auto",
    positive_class: str | None = None,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify task + pick a model shortlist, with transparent heuristics fallback."""
    if target not in df.columns:
        raise MLDataError(f"Target column '{target}' was not found in the cleaned dataset.")
    task_requested = (task_requested or "auto").strip().lower()
    if task_requested not in {"auto", "classification", "regression"}:
        raise MLDataError("task must be one of: auto, classification, regression.")
    if profile is None:
        from .ingest import profile_dataframe

        profile = profile_dataframe(df, include_candidates=False)
    meta = next((c for c in profile["columns"] if c["name"] == target), None)
    if meta is None:
        raise MLDataError(f"Target column '{target}' was not found in the cleaned dataset.")
    caps = target_capabilities(df[target], target, len(df), meta)
    if not caps["eligible_tasks"]:
        raise MLDataError(f"'{target}' cannot be an ML target: {caps.get('reason') or 'unsupported target.'}")
    if task_requested in {"classification", "regression"} and task_requested not in caps["eligible_tasks"]:
        raise MLDataError(
            f"'{target}' cannot be used for {task_requested}. {caps.get('reason') or 'The target does not support that task.'}"
        )

    started = time.perf_counter()
    status = ollama_status()
    available = bool(status.get("ready") and status.get("model"))
    model_name = status.get("model") if available else None
    raw: dict[str, Any] | None = None
    error: str | None = None
    used_llm = False
    if available and model_name:
        try:
            payload = _compact_payload(df, target, caps, task_requested, positive_class, profile)
            content = _chat_ml(model_name, payload)
            raw = _parse_json(content)
            used_llm = True
        except Exception as exc:  # planner failure must not block transparent fallback
            error = str(exc)[:400]
            raw = None
            used_llm = False
    else:
        error = str(status.get("error") or "No local planner model is ready.")
    latency = int(round((time.perf_counter() - started) * 1000))
    plan = _validate_plan(
        raw,
        df=df,
        target=target,
        caps=caps,
        task_requested=task_requested,
        positive_class=positive_class,
        model_name=model_name,
        used_llm=used_llm,
        latency_ms=latency,
        status=status,
        error=error,
    )
    return plan
