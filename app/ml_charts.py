"""Figures for the predictive-modelling section and standalone model report."""

from __future__ import annotations

import math
import textwrap
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

from .charts import (
    CORAL,
    GRID,
    INK,
    MUTED,
    PAPER,
    SERIES,
    TEAL,
    _safe,
    _setup_style,
    _style_axis,
)


CMAP = LinearSegmentedColormap.from_list("lumen_confusion", ["#F7F4EC", "#CFE3DD", "#0F7C7A"])


def _wrap(value: str, width: int = 18) -> str:
    return "\n".join(textwrap.wrap(str(value), width=width)) or str(value)


def _fmt(value: Any, digits: int = 3) -> str:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(f):
        return "—"
    return f"{f:.{digits}f}"


def _compact_fmt(value: Any) -> str:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(f):
        return "—"
    return f"{f:,.3g}"


def _seaborn_style(fig: plt.Figure) -> None:
    fig.patch.set_facecolor(PAPER)


def _comparison(data: dict[str, Any], path: Path) -> None:
    rows = list(data.get("leaderboard") or [])
    if not rows:
        raise ValueError("No leaderboard rows")
    task = data["task"]
    k = len(rows)
    height = max(3.0, 1.7 + 0.42 * k)
    fig, ax = plt.subplots(figsize=(7.2, height))
    _seaborn_style(fig)
    _style_axis(ax, "x")
    y = np.arange(k)[::-1]
    cv_means = np.array([float(r["cv_mean"]) if r.get("cv_mean") is not None else 0.0 for r in rows])
    cv_stds = np.array([float(r["cv_std"]) if r.get("cv_std") is not None else 0.0 for r in rows])
    colors = [CORAL if i == 0 else (TEAL if i % 2 == 1 else "#4B8FB8") for i in range(k)]
    ax.barh(y, cv_means, height=0.56, color=colors, alpha=0.88, xerr=cv_stds, capsize=2.5, error_kw={"ecolor": INK, "elinewidth": 0.8, "alpha": 0.55}, zorder=3)
    test_key = "roc_auc" if task == "classification" else "r2"
    test_vals = [r.get("test_metrics", {}).get(test_key) if isinstance(r.get("test_metrics"), dict) else None for r in rows]
    for yi, val in zip(y, test_vals):
        if val is not None:
            ax.scatter([float(val)], [yi], marker="D", s=38, facecolor="#FFFFFF", edgecolor=INK, linewidth=1.0, zorder=6)
    ax.set_yticks(y)
    ax.set_yticklabels([_wrap(r["name"], 20) for r in rows], fontsize=8.3)
    if task == "classification":
        xmax = max(1.0, float(np.max(cv_means + cv_stds)) if len(cv_means) else 1.0)
        ax.set_xlim(0, min(1.08, xmax + 0.12))
        xlabel = "Cross-validated ROC AUC"
    else:
        lo = min(0.0, float(np.min(cv_means - cv_stds)) if len(cv_means) else 0.0)
        hi = max(1.0, float(np.max(cv_means + cv_stds)) if len(cv_means) else 1.0)
        ax.set_xlim(min(-0.05, lo - 0.12), hi + 0.1)
        xlabel = "Cross-validated R²"
        ax.axvline(0, color=GRID, linewidth=0.9, zorder=1)
    ax.set_xlabel(xlabel)
    handles = [
        Line2D([0], [0], color=CORAL, lw=7, alpha=0.88, label="CV mean (top model)"),
        Line2D([0], [0], color=TEAL, lw=7, alpha=0.88, label="CV mean (other models)"),
        Line2D([0], [0], marker="D", color="none", markerfacecolor="#FFFFFF", markeredgecolor=INK, markersize=6, label="Held-out test score"),
        Line2D([0], [0], color=INK, lw=0.9, alpha=0.55, label="±1 SD across folds"),
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=7.2, frameon=True, facecolor=PAPER, edgecolor="none", framealpha=0.92)
    ax.set_ylim(-0.65, k - 0.35)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def _roc_chart(data: dict[str, Any], path: Path) -> None:
    from sklearn.metrics import roc_curve

    y_test = np.asarray(data["y_test"])
    proba = data.get("proba")
    if proba is None:
        raise ValueError("No predicted probabilities")
    classes = list(data.get("classes") or [])
    k = len(classes)
    fig, ax = plt.subplots(figsize=(6.2, 4.9))
    _seaborn_style(fig)
    _style_axis(ax, "both")
    if k == 2:
        pos = int(data.get("positive_idx") if data.get("positive_idx") is not None else 1)
        y_bin = (y_test == pos).astype(int)
        fpr, tpr, _ = roc_curve(y_bin, proba[:, pos])
        auc = data.get("test_metrics", {}).get("roc_auc")
        ax.plot(fpr, tpr, color=TEAL, linewidth=2.4, zorder=5, label=f"{_safe(classes[pos])} (AUC = {_fmt(auc)})")
        ax.fill_between(fpr, tpr, 0, color=TEAL, alpha=0.09, zorder=2)
    else:
        palette = [CORAL, TEAL, "#C99534", "#223B5E", "#8B7AB5", "#6E9C78", "#C97990", "#4B8FB8"]
        for i, label in enumerate(classes):
            y_bin = (y_test == i).astype(int)
            if y_bin.min() == y_bin.max():
                continue
            fpr, tpr, _ = roc_curve(y_bin, proba[:, i])
            auc = None
            for pc in data.get("test_metrics", {}).get("per_class", []):
                if pc.get("label") == label:
                    auc = pc.get("roc_auc")
                    break
            ax.plot(
                fpr, tpr, linewidth=2.0 if i < 6 else 1.4, color=palette[i % len(palette)],
                alpha=0.95 if i < 8 else 0.75,
                label=f"{_safe(label)} (AUC = {_fmt(auc)})",
            )
    ax.plot([0, 1], [0, 1], linestyle="--", color=MUTED, linewidth=1.1, alpha=0.75, label="Chance (AUC = 0.50)")
    ax.set_xlim(-0.01, 1.01)
    ax.set_ylim(-0.01, 1.04)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.legend(loc="lower right", fontsize=7.6, frameon=True, facecolor=PAPER, edgecolor="none", framealpha=0.93)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def _confusion_chart(data: dict[str, Any], path: Path) -> None:
    conf = data.get("confusion") or {}
    labels = [str(v) for v in conf.get("labels", [])]
    matrix = np.asarray(conf.get("matrix", []), dtype=float)
    n = len(labels)
    if n == 0 or matrix.shape != (n, n):
        raise ValueError("Invalid confusion matrix")
    row_sums = matrix.sum(axis=1, keepdims=True)
    norm = np.divide(matrix, row_sums, out=np.zeros_like(matrix), where=row_sums != 0)
    size = min(7.2, max(4.4, 2.4 + 0.56 * n))
    fig, ax = plt.subplots(figsize=(size + 0.9, size))
    _seaborn_style(fig)
    ax.imshow(norm, cmap=CMAP, vmin=0, vmax=1, aspect="equal")
    for i in range(n):
        for j in range(n):
            value = int(matrix[i, j])
            frac = norm[i, j]
            color = "#FFFFFF" if frac > 0.62 else INK
            ax.text(j, i, f"{value:,}", ha="center", va="center", fontsize=8.2 if n <= 8 else 6.8, color=color, fontweight="bold" if i == j else "normal")
    ax.set_xticks(np.arange(n))
    ax.set_yticks(np.arange(n))
    max_label = max((len(x) for x in labels), default=0)
    wrapped = [_wrap(x, 11 if n > 6 else 16) for x in labels]
    ax.set_xticklabels(wrapped, rotation=32 if max_label > 8 or n > 5 else 0, ha="right" if (max_label > 8 or n > 5) else "center", fontsize=8.0 if n <= 9 else 7.0)
    ax.set_yticklabels(wrapped, fontsize=8.0 if n <= 9 else 7.0)
    ax.set_xlabel("Predicted label")
    ax.set_ylabel("Actual label")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, pad=4)
    ax.set_xticks(np.arange(-0.5, n, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, n, 1), minor=True)
    ax.grid(which="minor", color=PAPER, linewidth=2.0)
    ax.tick_params(which="minor", length=0)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def _importance_chart(data: dict[str, Any], path: Path) -> None:
    items = list(data.get("importance") or [])
    if not items:
        raise ValueError("No feature importance items")
    top = items[:10]
    n = len(top)
    fig, ax = plt.subplots(figsize=(7.2, max(3.1, 1.6 + 0.4 * n)))
    _seaborn_style(fig)
    _style_axis(ax, "x")
    y = np.arange(n)[::-1]
    means = np.array([float(it.get("importance_mean") or 0.0) for it in top])
    stds = np.array([float(it.get("importance_std") or 0.0) for it in top])
    colors = [CORAL if i == 0 else TEAL for i in range(n)]
    ax.barh(y, means, height=0.56, color=colors, alpha=0.86, xerr=stds, capsize=2.5, error_kw={"ecolor": INK, "elinewidth": 0.8, "alpha": 0.5}, zorder=3)
    ax.axvline(0, color=INK, linewidth=0.8, alpha=0.45, zorder=1)
    ax.set_yticks(y)
    ax.set_yticklabels([_wrap(it.get("label") or it.get("feature") or "", 20) for it in top], fontsize=8.2)
    metric = data.get("importance_metric") or "score"
    ax.set_xlabel(f"Drop in test {_safe(metric)} when shuffled")
    ax.set_ylim(-0.65, n - 0.35)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def _predicted_actual_chart(data: dict[str, Any], path: Path) -> None:
    y = np.asarray(data.get("y_test"), dtype=float)
    pred = np.asarray(data.get("y_pred"), dtype=float)
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    _seaborn_style(fig)
    _style_axis(ax, "both")
    ax.scatter(y, pred, s=22, color=TEAL, alpha=0.6, linewidth=0.0, zorder=3, label="Test records")
    lo = float(min(np.min(y), np.min(pred)))
    hi = float(max(np.max(y), np.max(pred)))
    pad = max((hi - lo) * 0.06, 1e-9)
    ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], color=CORAL, linewidth=2.0, zorder=4, label="Perfect prediction")
    ax.set_xlim(lo - pad, hi + pad)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_xlabel(f"Actual {_safe(data.get('target_label', 'target'))}")
    ax.set_ylabel(f"Predicted {_safe(data.get('target_label', 'target'))}")
    ax.legend(loc="upper left", fontsize=7.6, frameon=True, facecolor=PAPER, edgecolor="none", framealpha=0.93)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def _residuals_chart(data: dict[str, Any], path: Path) -> None:
    y = np.asarray(data.get("y_test"), dtype=float)
    pred = np.asarray(data.get("y_pred"), dtype=float)
    resid = y - pred
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    _seaborn_style(fig)
    _style_axis(ax, "both")
    ax.scatter(pred, resid, s=22, color=TEAL, alpha=0.6, linewidth=0.0, zorder=3)
    ax.axhline(0, color=CORAL, linewidth=1.9, zorder=4)
    ax.set_xlabel("Predicted value")
    ax.set_ylabel("Residual (actual − predicted)")
    ymax = max(abs(float(np.min(resid))), abs(float(np.max(resid))), 1e-9)
    ax.set_ylim(-ymax * 1.15, ymax * 1.15)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def render_ml_charts(data: dict[str, Any], charts_dir: Path) -> list[dict[str, Any]]:
    """Render ML figures; returns public chart entries without URLs."""
    _setup_style()
    charts_dir.mkdir(parents=True, exist_ok=True)
    task = data["task"]
    best = data.get("best_model") or "Best model"
    selection = data.get("selection_scoring")
    metrics = data.get("test_metrics") or {}
    n_test = int(metrics.get("n_test") or len(data.get("y_test") or []))
    specs: list[dict[str, Any]] = []
    if task == "classification":
        cv_sub = "Cross-validated ROC AUC" if len(data.get("classes") or []) == 2 else "Cross-validated ROC AUC (OvR macro)"
        specs.append({
            "kind": "comparison", "file": "ml_1_comparison.png",
            "title": "Model comparison",
            "subtitle": f"{cv_sub} with ±1 SD · white diamonds mark held-out test ROC AUC",
            "caption": "Bars show mean cross-validation ROC AUC with ±1 SD error bars. White diamonds show each model's ROC AUC on the held-out test set. The winner is chosen from cross-validation only.",
            "render": _comparison,
        })
        if metrics.get("roc_auc") is not None:
            specs.append({
                "kind": "roc", "file": "ml_2_roc.png",
                "title": "ROC curves — held-out test set",
                "subtitle": (
                    f"Held-out test set · {best} · AUC = {_fmt(metrics.get('roc_auc'))}"
                    if len(data.get("classes") or []) == 2
                    else f"Held-out test set · one-vs-rest · macro AUC = {_fmt(metrics.get('roc_auc'))}"
                ),
                "caption": "The true-positive rate is plotted against the false-positive rate across thresholds. The dashed diagonal is chance-level performance; curves closer to the top-left corner discriminate better.",
                "render": _roc_chart,
            })
        specs.append({
            "kind": "confusion", "file": "ml_3_confusion.png",
            "title": "Confusion matrix — held-out test set",
            "subtitle": f"Held-out test set · n = {n_test:,} · rows are actual classes, columns are predictions",
            "caption": "Cell counts are test-set records. The diagonal contains correct predictions; off-diagonal cells show where classes were confused. Shading is row-normalised.",
            "render": _confusion_chart,
        })
        specs.append({
            "kind": "importance", "file": "ml_4_importance.png",
            "title": "What the model relies on",
            "subtitle": f"Permutation importance · drop in test {data.get('importance_metric') or 'ROC AUC'} when a feature is shuffled",
            "caption": "Permutation importance measures how much hold-out performance falls when a predictor is randomly shuffled. Larger drops mean greater reliance; correlated predictors can share or mask importance.",
            "render": _importance_chart,
        })
    else:
        specs.append({
            "kind": "comparison", "file": "ml_1_comparison.png",
            "title": "Model comparison",
            "subtitle": "Cross-validated R² with ±1 SD · white diamonds mark held-out test R²",
            "caption": "Bars show mean cross-validation R² with ±1 SD error bars. White diamonds show each model's R² on the held-out test set. The winner is chosen from cross-validation only.",
            "render": _comparison,
        })
        specs.append({
            "kind": "predicted_actual", "file": "ml_2_predicted_actual.png",
            "title": "Predicted vs actual — held-out test set",
            "subtitle": f"Held-out test set · n = {n_test:,} · R² = {_fmt(metrics.get('r2'))} · RMSE = {_compact_fmt(metrics.get('rmse'))}",
            "caption": "Each point is a test record: actual target on the horizontal axis, predicted target on the vertical axis. Points near the diagonal indicate accurate predictions; systematic curvature suggests a missed nonlinear pattern.",
            "render": _predicted_actual_chart,
        })
        specs.append({
            "kind": "residuals", "file": "ml_3_residuals.png",
            "title": "Residuals — held-out test set",
            "subtitle": f"Residual = actual − predicted · n = {n_test:,} · mean {_compact_fmt(metrics.get('residual_mean'))}",
            "caption": "Residuals should scatter roughly evenly around zero without a strong funnel or curve. Patterns suggest bias, heteroscedasticity, or a missing structure the model did not capture.",
            "render": _residuals_chart,
        })
        specs.append({
            "kind": "importance", "file": "ml_4_importance.png",
            "title": "What the model relies on",
            "subtitle": f"Permutation importance · drop in test {data.get('importance_metric') or 'R²'} when a feature is shuffled",
            "caption": "Permutation importance measures how much hold-out R² falls when a predictor is randomly shuffled. Larger drops mean greater reliance; correlated predictors can share or mask importance.",
            "render": _importance_chart,
        })
    out: list[dict[str, Any]] = []
    for index, spec in enumerate(specs, start=1):
        path = charts_dir / spec["file"]
        try:
            spec["render"](data, path)
            if path.exists() and path.stat().st_size > 1000:
                out.append({
                    "id": f"ml-{index}",
                    "kind": spec["kind"],
                    "title": spec["title"],
                    "subtitle": spec["subtitle"],
                    "caption": spec["caption"],
                    "file": spec["file"],
                })
        except Exception:
            continue
    return out
