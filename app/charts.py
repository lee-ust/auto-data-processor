"""Matplotlib chart rendering for web and PDF reports."""

from __future__ import annotations

import math
import os
import textwrap
import warnings
from pathlib import Path
from typing import Any

from .config import DATA_DIR

os.environ.setdefault("MPLCONFIGDIR", str(DATA_DIR / ".mplconfig"))
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D

from .stats_engine import _prepare_groups, label_column


PAPER = "#FBFAF6"
INK = "#16233A"
MUTED = "#6A7168"
GRID = "#DED8CC"
TEAL = "#0F7C7A"
CORAL = "#E26449"
GOLD = "#D5A13E"
NAVY = "#223B5E"
LILAC = "#8B7AB5"
SAGE = "#6E9C78"
ROSE = "#C97990"
SKY = "#4B8FB8"
SERIES = [CORAL, TEAL, GOLD, NAVY, LILAC, SAGE, ROSE, SKY]
HEAT_CMAP = LinearSegmentedColormap.from_list("lumen_diverging", ["#D35F47", "#F2EDE4", "#0F7C7A"])


def _setup_style() -> None:
    candidates = [
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/segoeuisl.ttf"),
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for path in candidates:
        if path.exists():
            try:
                font_manager.fontManager.addfont(str(path))
                available.add(font_manager.FontProperties(fname=str(path)).get_name())
            except Exception:
                pass
    family = ["Segoe UI", "DejaVu Sans"] if "Segoe UI" in available else ["DejaVu Sans"]
    plt.rcParams.update(
        {
            "font.family": family,
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "axes.edgecolor": GRID,
            "axes.linewidth": 0.8,
            "figure.facecolor": PAPER,
            "axes.facecolor": PAPER,
            "savefig.facecolor": PAPER,
            "legend.frameon": False,
            "legend.fontsize": 8,
            "axes.unicode_minus": False,
            "figure.dpi": 170,
            "savefig.dpi": 170,
        }
    )


def _safe(text: Any) -> str:
    return str(text).replace("$", r"\$")


def _style_axis(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.7, alpha=0.75, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=4)


def _box_chart(df: pd.DataFrame, spec: dict[str, Any], path: Path) -> None:
    groups, labels = _prepare_groups(df, spec["outcome"], spec["group"])
    k = len(groups)
    n_total = sum(len(g) for g in groups)
    fig, ax = plt.subplots(figsize=(7.2, 4.35))
    positions = np.arange(1, k + 1)
    _style_axis(ax)

    colors = [SERIES[i % len(SERIES)] for i in range(k)]
    bp = ax.boxplot(
        groups,
        positions=positions,
        widths=0.48,
        patch_artist=True,
        showfliers=False,
        whis=1.5,
        zorder=3,
        medianprops={"color": INK, "linewidth": 1.7, "zorder": 6},
        whiskerprops={"color": INK, "linewidth": 1.0, "alpha": 0.65, "zorder": 4},
        capprops={"color": INK, "linewidth": 1.0, "alpha": 0.65, "zorder": 4},
        boxprops={"linewidth": 0.9, "edgecolor": INK},
    )
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.27)
        patch.set_edgecolor(color)
    # Means as white diamonds over the boxes.
    means = [float(np.mean(g)) for g in groups]
    ax.scatter(
        positions,
        means,
        marker="D",
        s=38,
        facecolor="#FFFFFF",
        edgecolor=INK,
        linewidth=1.0,
        zorder=8,
    )
    if n_total <= 600:
        rng = np.random.default_rng(23)
        for pos, g, color in zip(positions, groups, colors):
            x = pos + rng.uniform(-0.15, 0.15, size=len(g))
            size = 12 if n_total <= 220 else (6 if n_total <= 420 else 3.5)
            ax.scatter(
                x,
                g,
                s=size,
                color=color,
                alpha=0.62 if n_total <= 220 else 0.5,
                linewidth=0,
                zorder=5,
            )
    tick_labels = [
        f"{_safe(label)}\nn = {len(g):,}" if len(str(label)) <= 14 else f"{_safe(label)}\nn = {len(g):,}"
        for label, g in zip(labels, groups)
    ]
    ax.set_xticks(positions)
    ax.set_xticklabels(tick_labels, fontsize=8.6)
    if k > 5 or any(len(str(x)) > 12 for x in labels):
        for tick in ax.get_xticklabels():
            tick.set_rotation(18)
            tick.set_ha("right")
    ax.set_ylabel(_safe(spec["outcome_label"]))
    ax.set_xlabel(_safe(spec["group_label"]), labelpad=8)
    ax.set_xlim(0.35, k + 0.65)
    # Headroom for the annotation and data jitter.
    ymin, ymax = ax.get_ylim()
    pad = (ymax - ymin) * 0.1 if ymax > ymin else 1.0
    ax.set_ylim(ymin - pad * 0.25, ymax + pad)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def _scatter_chart(df: pd.DataFrame, spec: dict[str, Any], path: Path) -> None:
    xcol, ycol = spec["x"], spec["y"]
    sub = df[[xcol, ycol]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(sub) < 3:
        raise ValueError("Not enough complete pairs for scatter plot.")
    x = sub[xcol].to_numpy(dtype=float)
    y = sub[ycol].to_numpy(dtype=float)
    n = len(sub)
    # For very large tables, sample only the points drawn; statistics stay full.
    if n > 4000:
        idx = np.random.default_rng(11).choice(n, size=4000, replace=False)
        xs, ys = x[idx], y[idx]
    else:
        xs, ys = x, y
    fig, ax = plt.subplots(figsize=(7.2, 4.35))
    _style_axis(ax, "both")
    if n > 1500:
        hb = ax.hexbin(xs, ys, gridsize=34, cmap="BuGn", mincnt=1, linewidths=0.15, edgecolors=PAPER, zorder=2)
        cbar = fig.colorbar(hb, ax=ax, pad=0.02, fraction=0.045)
        cbar.set_label("Records", fontsize=8)
        cbar.ax.tick_params(labelsize=7.5)
        cbar.outline.set_visible(False)
    else:
        ax.scatter(xs, ys, s=17, color=TEAL, alpha=0.58, linewidth=0, zorder=3)
    if n >= 3 and np.ptp(x) > 0:
        slope, intercept = np.polyfit(x, y, 1)
        xg = np.linspace(float(np.min(x)), float(np.max(x)), 120)
        yg = intercept + slope * xg
        ax.plot(xg, yg, color=CORAL, linewidth=2.0, zorder=5)
        resid = y - (intercept + slope * x)
        s_err = math.sqrt(float(np.sum(resid**2)) / max(1, n - 2))
        sxx = float(np.sum((x - x.mean()) ** 2))
        if sxx > 0 and n > 2:
            from scipy import stats as _stats

            tcrit = float(_stats.t.ppf(0.975, n - 2))
            se = s_err * np.sqrt(1 / n + (xg - x.mean()) ** 2 / sxx)
            ax.fill_between(xg, yg - tcrit * se, yg + tcrit * se, color=CORAL, alpha=0.12, linewidth=0, zorder=2)
    ax.set_xlabel(_safe(spec["x_label"]))
    ax.set_ylabel(_safe(spec["y_label"]))
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def _association_chart(df: pd.DataFrame, spec: dict[str, Any], path: Path) -> None:
    c1, c2 = spec["columns"]
    sub = df[[c1, c2]].dropna().astype("string")
    if len(sub) < 2:
        raise ValueError("Not enough rows for association chart.")
    # Keep consistent ordering with the table test.
    from .stats_engine import _sort_groups

    row_levels = _sort_groups(sub[c1])[1]
    col_levels = _sort_groups(sub[c2])[1]
    counts = pd.crosstab(sub[c1], sub[c2]).reindex(index=row_levels, columns=col_levels, fill_value=0)
    totals = counts.sum(axis=1).replace(0, np.nan)
    pct = counts.div(totals, axis=0) * 100
    fig_h = max(3.6, 1.8 + 0.55 * len(row_levels) + 0.18 * max(0, math.ceil(len(col_levels) / 4) - 1))
    fig, ax = plt.subplots(figsize=(7.2, fig_h))
    _style_axis(ax, "x")
    y_pos = np.arange(len(row_levels))[::-1]
    left = np.zeros(len(row_levels))
    for j, col in enumerate(col_levels):
        vals = pct[col].fillna(0).to_numpy(dtype=float)
        color = SERIES[j % len(SERIES)]
        ax.barh(y_pos, vals, left=left, height=0.58, color=color, edgecolor=PAPER, linewidth=1.0, label=_safe(col), zorder=3)
        for yi, (l, v) in enumerate(zip(left, vals)):
            if v >= 9:
                ax.text(l + v / 2, y_pos[yi], f"{v:.0f}%", ha="center", va="center", fontsize=7.6, color="#FFFFFF", fontweight="bold", zorder=5)
        left = left + vals
    ax.set_yticks(y_pos)
    ax.set_yticklabels([_safe(x) for x in row_levels], fontsize=8.6)
    ax.set_xlim(0, 100)
    ax.set_xlabel(f"Share of each {_safe(spec['column_labels'][0])} category (%)")
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.legend(
        title=spec["column_labels"][1],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=min(4, len(col_levels)),
        handlelength=0.9,
        columnspacing=1.2,
        title_fontsize=8,
    )
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def _distributions_chart(df: pd.DataFrame, spec: dict[str, Any], path: Path) -> None:
    cols = spec["columns"][:4]
    labels = spec.get("column_labels") or [label_column(c) for c in cols]
    k = len(cols)
    ncols = 2 if k > 1 else 1
    nrows = max(1, math.ceil(k / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(7.2, 1.75 + 1.95 * nrows), squeeze=False)
    axes_flat = list(axes.flatten())
    for idx, (ax, col, lab) in enumerate(zip(axes_flat, cols, labels)):
        s = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
        if not len(s):
            ax.axis("off")
            continue
        _style_axis(ax)
        unique = np.unique(s)
        if len(unique) <= 12:
            bins = max(2, len(unique))
            if len(unique) <= 4:
                hist, edges = np.histogram(s, bins=np.arange(unique.min() - 0.5, unique.max() + 1.5, 1))
                centers = (edges[:-1] + edges[1:]) / 2
                ax.bar(centers, hist, width=0.82, color=TEAL, alpha=0.6, edgecolor=PAPER, linewidth=1.0, zorder=3)
            else:
                ax.hist(s, bins=bins, color=TEAL, alpha=0.6, edgecolor=PAPER, linewidth=1.0, zorder=3)
        else:
            ax.hist(s, bins=26, color=TEAL, alpha=0.6, edgecolor=PAPER, linewidth=0.7, zorder=3)
        mean = float(np.mean(s))
        median = float(np.median(s))
        ax.axvline(mean, color=TEAL, linestyle="--", linewidth=1.5, zorder=5)
        ax.axvline(median, color=CORAL, linestyle="-", linewidth=1.7, zorder=6)
        ax.set_title(_safe(lab), loc="left", fontsize=9.4, fontweight="bold", pad=6)
        if idx % ncols == 0:
            ax.set_ylabel("Count")
        if idx == 0:
            handles = [
                Line2D([0], [0], color=TEAL, linestyle="--", lw=1.5, label="Mean"),
                Line2D([0], [0], color=CORAL, linestyle="-", lw=1.7, label="Median"),
            ]
            ax.legend(handles=handles, loc="upper right", fontsize=7.2, handlelength=1.6, borderaxespad=0.2)
    for ax in axes_flat[k:]:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def _heatmap_chart(spec: dict[str, Any], path: Path) -> None:
    labels = spec.get("labels") or [label_column(c) for c in spec["columns"]]
    matrix = np.array(spec["matrix"], dtype=float)
    n = matrix.shape[0]
    wrapped = [textwrap.fill(_safe(lab), width=12) for lab in labels]
    size = 7.2
    height = max(4.1, 2.0 + 0.56 * n)
    fig, ax = plt.subplots(figsize=(size, height))
    norm = TwoSlopeNorm(vmin=-1, vcenter=0, vmax=1)
    im = ax.imshow(matrix, cmap=HEAT_CMAP, norm=norm, aspect="auto")
    ax.set_xticks(np.arange(n))
    ax.set_yticks(np.arange(n))
    ax.set_xticklabels(wrapped, rotation=35, ha="right", rotation_mode="anchor", fontsize=8.2)
    ax.set_yticklabels(wrapped, fontsize=8.2)
    for i in range(n):
        for j in range(n):
            val = matrix[i, j]
            if not np.isfinite(val):
                txt = "—"
            else:
                txt = f"{val:.2f}"
            color = "#FFFFFF" if np.isfinite(val) and abs(val) > 0.62 else INK
            ax.text(j, i, txt, ha="center", va="center", fontsize=7.9, color=color, fontweight="bold" if i == j else "normal")
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, pad=4)
    ax.set_xticks(np.arange(-0.5, n, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, n, 1), minor=True)
    ax.grid(which="minor", color=PAPER, linewidth=2.0)
    ax.tick_params(which="minor", length=0)
    cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03, ticks=[-1, -0.5, 0, 0.5, 1])
    cbar.set_label("Pearson r", fontsize=8)
    cbar.ax.tick_params(labelsize=7.5, length=0)
    cbar.outline.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def render_charts(
    df: pd.DataFrame,
    specs: list[dict[str, Any]],
    charts_dir: Path,
    *,
    correlations: dict[str, Any],
) -> dict[str, str]:
    """Render every chart spec; returns {spec_id: filename} for successes."""
    _setup_style()
    charts_dir.mkdir(parents=True, exist_ok=True)
    generated: dict[str, str] = {}
    for spec in specs:
        try:
            spec_id = spec["id"]
            kind = spec["kind"]
            filename = f"{spec_id.replace('-', '_')}_{kind}.png"
            path = charts_dir / filename
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if kind == "box":
                    _box_chart(df, spec, path)
                elif kind == "scatter":
                    _scatter_chart(df, spec, path)
                elif kind == "association":
                    _association_chart(df, spec, path)
                elif kind == "distributions":
                    _distributions_chart(df, spec, path)
                elif kind == "heatmap":
                    local_spec = dict(spec)
                    local_spec["matrix"] = correlations.get("matrix", [])
                    _heatmap_chart(local_spec, path)
                else:
                    continue
            if path.exists() and path.stat().st_size > 1000:
                generated[spec_id] = filename
        except Exception:
            # One failed chart should never block a report or PDF.
            continue
    return generated
