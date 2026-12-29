"""Deterministic statistical engine for Lumen reports.

Everything a reader sees as a number is computed here with SciPy/NumPy. The
local LLM only proposes which columns and tests to use. The engine validates
assumptions, adapts/annotates tests where appropriate, controls the false
discovery rate across the planned tests, and writes plain-language summaries.
"""

from __future__ import annotations

import math
import warnings
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from .config import ALPHA
from .ingest import _to_text, infer_kind


EXCLUDED_ROLES = {"identifier", "datetime", "ignore", "text"}
ACRONYMS = {
    "bp",
    "bmi",
    "hr",
    "hdl",
    "ldl",
    "wbc",
    "rbc",
    "hba1c",
    "spo2",
    "ecg",
    "bpm",
    "vo2",
    "iqr",
    "id",
    "ids",
    "kpi",
    "roi",
    "cm",
    "mm",
    "km",
    "kg",
    "mg",
    "ml",
    "ms",
    "hz",
}
ROLE_LABELS = {
    "outcome": "Outcome",
    "group": "Group",
    "covariate": "Covariate",
    "identifier": "Identifier",
    "datetime": "Date / time",
    "ignore": "Excluded",
    "text": "Free text",
}
TEST_LABELS = {
    "welch_t": "Welch's t-test",
    "student_t": "Student's t-test",
    "mann_whitney": "Mann–Whitney U test",
    "anova": "One-way ANOVA",
    "kruskal_wallis": "Kruskal–Wallis test",
    "chi_square": "Chi-square test of independence",
    "fisher_exact": "Fisher's exact test",
    "pearson": "Pearson correlation",
    "spearman": "Spearman rank correlation",
}


class StatsError(RuntimeError):
    """A planned test could not be computed from the cleaned data."""


def label_column(name: Any) -> str:
    """Human-friendly label used in titles and narrative text."""
    text = str(name).replace("_", " ").replace("-", " ").strip()
    words = text.split()
    out: list[str] = []
    for word in words:
        lower = word.lower()
        if lower in ACRONYMS:
            out.append(word.upper())
        elif word.isupper() and len(word) > 1:
            out.append(word)
        else:
            out.append(word[:1].upper() + word[1:])
    return " ".join(out) if out else str(name)


def _role_reason(
    name: str,
    kind: str,
    role: str,
    entry: dict[str, Any],
    used_outcomes: set[str],
    used_groups: set[str],
) -> str:
    """Human-readable, deterministic explanation of a column's role.

    Roles are chosen by the planner; these supporting lines are kept factual and
    free of internal candidate IDs or claims about results.
    """
    if role == "identifier":
        return "Record identifier; kept for traceability and excluded from tests."
    if role == "datetime":
        return "Date/time field; described for context, not tested."
    if role == "outcome":
        return (
            "Numeric outcome used in at least one planned comparison."
            if name in used_outcomes
            else "Numeric measure classified as an outcome."
        )
    if role == "group":
        return (
            "Grouping factor used for at least one planned comparison."
            if name in used_groups
            else "Categorical factor available for grouping."
        )
    if role == "covariate":
        return "Numeric measure retained for context and correlation checks."
    if kind == "text":
        return "Free text; excluded from standard statistical tests."
    if entry.get("constant"):
        return "Constant column; there is no variation to analyse."
    if float(entry.get("missing_pct") or 0) >= 50:
        return "Mostly missing; excluded from tests."
    return "Excluded from testing by the analysis plan."


def _finite(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _r(value: Any, digits: int = 6) -> float | None:
    f = _finite(value)
    return round(f, digits) if f is not None else None


def _clean_p(value: Any) -> float | None:
    """Store p/q-values at full precision so tiny values never round to zero."""
    f = _finite(value)
    if f is None:
        return None
    return max(0.0, min(1.0, f))


def _p_only(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"= {p:.3f}"


def _p_phrase(p: float, symbol: str = "p") -> str:
    return f"{symbol} < 0.001" if p < 0.001 else f"{symbol} = {p:.3f}"


def _smart(x: Any) -> str:
    f = _finite(x)
    if f is None:
        return "—"
    ax = abs(f)
    if ax >= 1000:
        return f"{f:,.0f}"
    if ax >= 100:
        return f"{f:,.1f}"
    return f"{f:,.2f}"


def _signed(x: float, digits: int = 2) -> str:
    return f"{x:.{digits}f}"


def _df_text(df: float | None) -> str:
    if df is None:
        return ""
    rounded = round(df)
    if abs(df - rounded) < 0.05:
        return str(int(rounded))
    return f"{df:.1f}"


def _magnitude(value: float | None, thresholds: tuple[float, float, float]) -> str:
    if value is None:
        return "not estimable"
    a = abs(value)
    if a < thresholds[0]:
        return "negligible"
    if a < thresholds[1]:
        return "small"
    if a < thresholds[2]:
        return "moderate"
    return "large"


def _mean_sd(values: np.ndarray) -> tuple[float, float | None]:
    n = len(values)
    mean = float(np.mean(values)) if n else float("nan")
    sd = float(np.std(values, ddof=1)) if n > 1 else None
    return mean, sd


def _group_label(value: Any) -> str:
    return _to_text(value)


def _sort_groups(series: pd.Series) -> tuple[list[Any], list[str]]:
    values = list(pd.unique(series.dropna()))
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        values.sort(key=lambda v: float(v))
    else:
        values.sort(key=lambda v: _group_label(v).casefold())
    return values, [_group_label(v) for v in values]


def _prepare_groups(
    df: pd.DataFrame, outcome: str, group_col: str
) -> tuple[list[np.ndarray], list[str]]:
    sub = df[[outcome, group_col]].copy()
    sub[outcome] = pd.to_numeric(sub[outcome], errors="coerce")
    sub = sub.dropna(subset=[outcome, group_col])
    if len(sub) < 6:
        raise StatsError("Not enough complete cases for this group comparison.")
    levels, labels = _sort_groups(sub[group_col])
    groups: list[np.ndarray] = []
    for level in levels:
        vals = (
            sub.loc[sub[group_col] == level, outcome]
            .astype(float)
            .to_numpy(dtype=float)
        )
        groups.append(vals)
    if any(len(g) < 2 for g in groups):
        raise StatsError("Every group needs at least two non-missing observations.")
    return groups, labels


def _group_summaries(groups: list[np.ndarray], labels: list[str]) -> list[dict[str, Any]]:
    out = []
    for g, label in zip(groups, labels):
        n = int(len(g))
        mean, sd = _mean_sd(g)
        q1, median, q3 = np.percentile(g, [25, 50, 75]) if n else (np.nan, np.nan, np.nan)
        out.append(
            {
                "label": label,
                "n": n,
                "mean": _r(mean),
                "sd": _r(sd),
                "median": _r(median),
                "q1": _r(q1),
                "q3": _r(q3),
                "min": _r(np.min(g)),
                "max": _r(np.max(g)),
            }
        )
    return out


def _normality_for_groups(groups: list[np.ndarray], labels: list[str]) -> tuple[bool, list[str], list[dict[str, Any]]]:
    """Return (all_pass, detail_parts, structured_checks)."""
    checks: list[dict[str, Any]] = []
    parts: list[str] = []
    all_pass = True
    for g, label in zip(groups, labels):
        n = len(g)
        if n < 3:
            checks.append(
                {
                    "group": label,
                    "test": "Normality not tested",
                    "p_value": None,
                    "passed": None,
                    "note": "Fewer than 3 observations.",
                }
            )
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if n <= 5000:
                    _, p = stats.shapiro(g)
                    test_name = "Shapiro–Wilk"
                else:
                    _, p = stats.normaltest(g)
                    test_name = "D'Agostino K²"
            p = float(p)
            if not math.isfinite(p):
                raise ValueError("non-finite p")
            passed = bool(p >= 0.05)
            checks.append(
                {
                    "group": label,
                    "test": test_name,
                    "p_value": _clean_p(p),
                    "passed": passed,
                    "note": "Large-sample normality tests are sensitive to small deviations."
                    if n > 5000
                    else None,
                }
            )
            parts.append(f"{label}: p {_p_only(p)}")
            all_pass = all_pass and passed
        except Exception:
            checks.append(
                {
                    "group": label,
                    "test": "Normality check unavailable",
                    "p_value": None,
                    "passed": None,
                    "note": "The normality test could not be computed for this group.",
                }
            )
    return all_pass, parts, checks


def _levene(groups: list[np.ndarray]) -> tuple[float | None, float | None]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            stat, p = stats.levene(*groups, center="median")
        return _r(stat, 6), _clean_p(p)
    except Exception:
        return None, None


def _effect(d: dict[str, Any]) -> dict[str, Any]:
    return d


def _compute_group(
    df: pd.DataFrame,
    analysis: dict[str, Any],
    profile_cols: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    outcome = analysis["columns"][0]
    group_col = analysis["group"]
    planned_test = analysis["test"]
    groups, labels = _prepare_groups(df, outcome, group_col)
    k = len(groups)
    outcome_label = label_column(outcome)
    group_label = label_column(group_col)
    n_total = int(sum(len(g) for g in groups))
    summaries = _group_summaries(groups, labels)
    actual_test = planned_test
    adaptation_note: str | None = None
    test_changed = bool(analysis.get("test_changed"))

    # A Student t-test is only retained when variances look compatible; otherwise
    # Welch's t-test becomes the primary test and the switch is disclosed.
    levene_stat: float | None = None
    levene_p: float | None = None
    if actual_test in {"welch_t", "student_t"} and k == 2:
        levene_stat, levene_p = _levene(groups)
        if actual_test == "student_t" and levene_p is not None and levene_p < 0.05:
            actual_test = "welch_t"
            test_changed = True
            adaptation_note = (
                "Student's t-test was planned, but Levene's test indicated unequal "
                "variances (p < 0.05); Welch's t-test is reported instead."
            )

    # Normalize impossible tests defensively (the planner should already prevent these).
    if k == 2 and actual_test not in {"welch_t", "student_t", "mann_whitney"}:
        actual_test = "mann_whitney" if actual_test == "kruskal_wallis" else "welch_t"
        test_changed = True
    if k > 2 and actual_test not in {"anova", "kruskal_wallis"}:
        actual_test = "kruskal_wallis" if actual_test == "mann_whitney" else "anova"
        test_changed = True

    assumptions: list[dict[str, Any]] = []
    sensitivity: dict[str, Any] | None = None
    posthoc: dict[str, Any] | None = None
    result: dict[str, Any] = {
        "kind": "group",
        "outcome": outcome,
        "outcome_label": outcome_label,
        "group": group_col,
        "group_label": group_label,
        "groups": summaries,
        "n": n_total,
        "planned_test": planned_test,
        "test": actual_test,
        "test_label": TEST_LABELS[actual_test],
        "test_changed": test_changed,
        "adaptation_note": adaptation_note,
        "question": analysis.get("question") or f"Does {outcome_label} differ across {group_label}?",
        "rationale": analysis.get("rationale") or "",
        "origin": analysis.get("origin", "ai"),
        "effect": {},
        "statistic": None,
        "p_value": None,
        "df": None,
    }

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with np.errstate(all="ignore"):
            if actual_test in {"welch_t", "student_t"}:
                a, b = groups[0], groups[1]
                equal_var = actual_test == "student_t"
                t_res = stats.ttest_ind(a, b, equal_var=equal_var)
                t_stat, p_val = float(t_res.statistic), float(t_res.pvalue)
                if not (math.isfinite(t_stat) and math.isfinite(p_val)):
                    raise StatsError("The t-test returned a non-finite result.")
                va, vb = float(np.var(a, ddof=1)), float(np.var(b, ddof=1))
                na, nb = len(a), len(b)
                mean_a, mean_b = float(np.mean(a)), float(np.mean(b))
                diff = mean_a - mean_b
                if equal_var:
                    df_val = float(na + nb - 2)
                    sp2 = ((na - 1) * va + (nb - 1) * vb) / df_val
                    se = math.sqrt(sp2 * (1 / na + 1 / nb))
                    pooled_sd = math.sqrt(sp2)
                else:
                    df_val = (va / na + vb / nb) ** 2 / (
                        (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
                    )
                    se = math.sqrt(va / na + vb / nb)
                    pooled_sd = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
                t_crit = float(stats.t.ppf(0.975, df_val))
                ci = [diff - t_crit * se, diff + t_crit * se]
                d = diff / pooled_sd if pooled_sd > 0 else None
                result.update(
                    {
                        "statistic": _r(t_stat),
                        "p_value": _clean_p(p_val),
                        "df": _r(df_val, 4),
                        "mean_difference": _r(diff),
                        "ci": [_r(ci[0]), _r(ci[1])],
                        "effect": {
                            "name": "Cohen's d",
                            "symbol": "d",
                            "value": _r(d, 4),
                            "magnitude": _magnitude(d, (0.2, 0.5, 0.8)),
                        },
                    }
                )
                # Assumption checks
                normal_ok, normal_parts, normal_checks = _normality_for_groups(groups, labels)
                assumptions.append(
                    {
                        "name": "Normality within groups",
                        "passed": normal_ok,
                        "detail": "; ".join(normal_parts) if normal_parts else "Not enough data to test normality.",
                        "checks": normal_checks,
                    }
                )
                if levene_p is not None:
                    lev_detail = (
                        f"Levene's test (median-centered): p {_p_only(levene_p)} — "
                        + (
                            "no evidence of unequal variances."
                            if levene_p >= 0.05
                            else "variances appear unequal."
                        )
                    )
                    assumptions.append(
                        {
                            "name": "Homogeneity of variance",
                            "passed": None if actual_test == "welch_t" else bool(levene_p >= 0.05),
                            "detail": lev_detail
                            + (" Welch's t-test does not require equal variances." if actual_test == "welch_t" else ""),
                        }
                    )
                if not normal_ok:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        mw = stats.mannwhitneyu(a, b, alternative="two-sided", method="auto")
                    sensitivity = {
                        "test": "mann_whitney",
                        "label": TEST_LABELS["mann_whitney"],
                        "statistic": _r(mw.statistic),
                        "p_value": _clean_p(mw.pvalue),
                        "note": "Non-parametric sensitivity check because a normality test flagged the outcome distribution.",
                    }

            elif actual_test == "mann_whitney":
                a, b = groups[0], groups[1]
                mw = stats.mannwhitneyu(a, b, alternative="two-sided", method="auto")
                U = float(mw.statistic)
                p_val = float(mw.pvalue)
                if not (math.isfinite(U) and math.isfinite(p_val)):
                    raise StatsError("The Mann–Whitney test returned a non-finite result.")
                na, nb = len(a), len(b)
                rb = 2 * U / (na * nb) - 1
                med_a, med_b = float(np.median(a)), float(np.median(b))
                result.update(
                    {
                        "statistic": _r(U),
                        "p_value": _clean_p(p_val),
                        "df": None,
                        "mean_difference": _r(float(np.mean(a)) - float(np.mean(b))),
                        "median_difference": _r(med_a - med_b),
                        "effect": {
                            "name": "Rank-biserial correlation",
                            "symbol": "r_rb",
                            "value": _r(rb, 4),
                            "magnitude": _magnitude(rb, (0.1, 0.3, 0.5)),
                        },
                    }
                )
                assumptions.append(
                    {
                        "name": "Distribution-free test",
                        "passed": None,
                        "detail": "Mann–Whitney U compares rank distributions and does not assume normality.",
                    }
                )

            elif actual_test == "anova":
                f_res = stats.f_oneway(*groups)
                F, p_val = float(f_res.statistic), float(f_res.pvalue)
                if not (math.isfinite(F) and math.isfinite(p_val)):
                    raise StatsError("The ANOVA returned a non-finite result.")
                grand = float(np.mean(np.concatenate(groups)))
                ss_between = float(sum(len(g) * (float(np.mean(g)) - grand) ** 2 for g in groups))
                ss_total = float(sum(float(np.sum((g - grand) ** 2)) for g in groups))
                eta2 = ss_between / ss_total if ss_total > 0 else None
                result.update(
                    {
                        "statistic": _r(F),
                        "p_value": _clean_p(p_val),
                        "df": [k - 1, n_total - k],
                        "effect": {
                            "name": "Eta squared",
                            "symbol": "η²",
                            "value": _r(eta2, 4),
                            "magnitude": _magnitude(eta2, (0.01, 0.06, 0.14)),
                        },
                        "group_ss_between": _r(ss_between),
                    }
                )
                normal_ok, normal_parts, normal_checks = _normality_for_groups(groups, labels)
                levene_stat, levene_p = _levene(groups)
                assumptions.append(
                    {
                        "name": "Normality within groups",
                        "passed": normal_ok,
                        "detail": "; ".join(normal_parts) if normal_parts else "Not enough data to test normality.",
                        "checks": normal_checks,
                    }
                )
                if levene_p is not None:
                    assumptions.append(
                        {
                            "name": "Homogeneity of variance",
                            "passed": bool(levene_p >= 0.05),
                            "detail": f"Levene's test (median-centered): p {_p_only(levene_p)}"
                            + ("" if levene_p >= 0.05 else " — group variances appear unequal."),
                        }
                    )
                if (not normal_ok) or (levene_p is not None and levene_p < 0.05):
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        kw = stats.kruskal(*groups)
                    sensitivity = {
                        "test": "kruskal_wallis",
                        "label": TEST_LABELS["kruskal_wallis"],
                        "statistic": _r(kw.statistic),
                        "p_value": _clean_p(kw.pvalue),
                        "note": "Non-parametric sensitivity check because an ANOVA assumption was flagged.",
                    }

            elif actual_test == "kruskal_wallis":
                kw = stats.kruskal(*groups)
                H, p_val = float(kw.statistic), float(kw.pvalue)
                if not (math.isfinite(H) and math.isfinite(p_val)):
                    raise StatsError("The Kruskal–Wallis test returned a non-finite result.")
                eps2 = (H - k + 1) / (n_total - k) if n_total > k else None
                if eps2 is not None:
                    eps2 = max(0.0, min(1.0, eps2))
                result.update(
                    {
                        "statistic": _r(H),
                        "p_value": _clean_p(p_val),
                        "df": k - 1,
                        "effect": {
                            "name": "Epsilon squared",
                            "symbol": "ε²",
                            "value": _r(eps2, 4),
                            "magnitude": _magnitude(eps2, (0.01, 0.06, 0.14)),
                        },
                    }
                )
                assumptions.append(
                    {
                        "name": "Distribution-free test",
                        "passed": None,
                        "detail": "Kruskal–Wallis compares rank distributions and does not assume normality.",
                    }
                )

    result["assumptions"] = assumptions
    result["sensitivity"] = sensitivity
    result["sensitivity"] = sensitivity

    # Pairwise post-hoc comparisons are computed now and retained only if the
    # omnibus test survives FDR correction.
    if k >= 3 and actual_test in {"anova", "kruskal_wallis"}:
        comparisons: list[dict[str, Any]] = []
        raw_ps: list[float] = []
        for i in range(k):
            for j in range(i + 1, k):
                a, b = groups[i], groups[j]
                if actual_test == "anova":
                    r = stats.ttest_ind(a, b, equal_var=False)
                    stat_val, p_val = float(r.statistic), float(r.pvalue)
                    diff = float(np.mean(a)) - float(np.mean(b))
                    sp2 = ((len(a) - 1) * float(np.var(a, ddof=1)) + (len(b) - 1) * float(np.var(b, ddof=1))) / (
                        len(a) + len(b) - 2
                    )
                    dd = diff / math.sqrt(sp2) if sp2 > 0 else None
                    comparisons.append(
                        {
                            "group_a": labels[i],
                            "group_b": labels[j],
                            "mean_difference": _r(diff),
                            "statistic": _r(stat_val),
                            "p_value": _clean_p(p_val),
                            "effect": {"name": "Cohen's d", "value": _r(dd, 4)},
                        }
                    )
                else:
                    r = stats.mannwhitneyu(a, b, alternative="two-sided", method="auto")
                    stat_val, p_val = float(r.statistic), float(r.pvalue)
                    comparisons.append(
                        {
                            "group_a": labels[i],
                            "group_b": labels[j],
                            "median_difference": _r(float(np.median(a)) - float(np.median(b))),
                            "statistic": _r(stat_val),
                            "p_value": _clean_p(p_val),
                            "effect": {
                                "name": "Rank-biserial correlation",
                                "value": _r(2 * stat_val / (len(a) * len(b)) - 1, 4),
                            },
                        }
                    )
                raw_ps.append(p_val)
        if raw_ps:
            adjusted = _holm(raw_ps)
            for comp, adj in zip(comparisons, adjusted):
                comp["p_adjusted"] = _clean_p(adj)
                comp["significant"] = bool(adj < 0.05)
            posthoc = {
                "method": "Holm",
                "pairwise_test": "Welch's t-test" if actual_test == "anova" else "Mann–Whitney U test",
                "comparisons": comparisons,
                "n_significant": int(sum(1 for c in comparisons if c["significant"])),
            }
    result["posthoc"] = posthoc
    return result


def _compute_association(
    df: pd.DataFrame, analysis: dict[str, Any]
) -> dict[str, Any]:
    c1, c2 = analysis["columns"]
    sub = df[[c1, c2]].dropna().copy()
    if len(sub) < 6:
        raise StatsError("Not enough complete cases for this association test.")
    sub[c1] = sub[c1].astype("string").str.strip()
    sub[c2] = sub[c2].astype("string").str.strip()
    sub = sub.dropna()
    levels1, levels2 = _sort_groups(sub[c1]), _sort_groups(sub[c2])[1]
    # Use a stable categorical order for the contingency table.
    sub[c1] = pd.Categorical(sub[c1].astype(str), categories=levels1[1], ordered=True)
    sub[c2] = pd.Categorical(sub[c2].astype(str), categories=levels2, ordered=True)
    table = pd.crosstab(sub[c1], sub[c2])
    obs = table.to_numpy(dtype=float)
    if obs.size == 0 or np.any(obs.sum(axis=0) == 0) or np.any(obs.sum(axis=1) == 0):
        raise StatsError("The contingency table has an empty category.")
    chi2, p, dof, expected = stats.chi2_contingency(obs, correction=False)
    n_total = int(obs.sum())
    r, c = obs.shape
    v = math.sqrt(float(chi2) / (n_total * min(r - 1, c - 1))) if n_total and min(r - 1, c - 1) > 0 else None
    min_expected = float(expected.min())
    pct_small = float(np.mean(expected < 5) * 100)
    actual_test = "chi_square"
    planned_test = analysis["test"]
    actual_label = TEST_LABELS["chi_square"]
    test_stat = float(chi2)
    p_val = float(p)
    df_val: int | None = int(dof)
    test_changed = bool(analysis.get("test_changed"))
    adaptation_note: str | None = None
    assume_passed = True
    if r == 2 and c == 2 and min_expected < 5:
        odds, fisher_p = stats.fisher_exact(obs, alternative="two-sided")
        actual_test = "fisher_exact"
        actual_label = TEST_LABELS["fisher_exact"]
        test_stat = float(odds)
        p_val = float(fisher_p)
        df_val = None
        test_changed = True
        adaptation_note = (
            "The 2×2 table had an expected cell count below 5, so Fisher's exact "
            "test is reported instead of the asymptotic chi-square test."
        )
        assume_passed = None
    elif min_expected < 1 or pct_small > 20:
        assume_passed = False
    assumptions = [
        {
            "name": "Expected cell counts",
            "passed": assume_passed,
            "detail": (
                f"Smallest expected count = {min_expected:.1f}; "
                f"{pct_small:.0f}% of cells have an expected count below 5."
                + (
                    " The chi-square approximation may be unreliable."
                    if assume_passed is False
                    else ""
                )
            ),
        }
    ]
    result: dict[str, Any] = {
        "kind": "association",
        "columns": [c1, c2],
        "column_labels": [label_column(c1), label_column(c2)],
        "planned_test": planned_test,
        "test": actual_test,
        "test_label": actual_label,
        "test_changed": test_changed,
        "adaptation_note": adaptation_note,
        "statistic": _r(test_stat),
        "chi_square": _r(chi2),
        "p_value": _clean_p(p_val),
        "df": df_val,
        "n": n_total,
        "table": {
            "row_variable": c1,
            "column_variable": c2,
            "row_levels": levels1[1],
            "column_levels": levels2,
            "counts": [[int(x) for x in row] for row in obs],
            "min_expected": _r(min_expected, 3),
        },
        "effect": {
            "name": "Cramér's V",
            "symbol": "V",
            "value": _r(v, 4),
            "magnitude": _magnitude(v, (0.1, 0.3, 0.5)),
        },
        "assumptions": assumptions,
        "sensitivity": None,
        "posthoc": None,
        "question": analysis.get("question") or f"Are {label_column(c1)} and {label_column(c2)} associated?",
        "rationale": analysis.get("rationale") or "",
        "origin": analysis.get("origin", "ai"),
    }
    return result


def _fisher_ci(r: float, n: int) -> list[float] | None:
    if n <= 3 or abs(r) >= 1:
        return None
    z = math.atanh(r)
    se = 1.0 / math.sqrt(n - 3)
    return [_r(math.tanh(z - 1.96 * se), 4), _r(math.tanh(z + 1.96 * se), 4)]


def _compute_correlation(
    df: pd.DataFrame, analysis: dict[str, Any]
) -> dict[str, Any]:
    c1, c2 = analysis["columns"]
    sub = df[[c1, c2]].apply(pd.to_numeric, errors="coerce").dropna()
    n_total = len(sub)
    if n_total < 3:
        raise StatsError("Not enough complete pairs for this correlation.")
    x = sub[c1].to_numpy(dtype=float)
    y = sub[c2].to_numpy(dtype=float)
    planned_test = analysis["test"]
    test = planned_test if planned_test in {"pearson", "spearman"} else "pearson"
    test_changed = bool(analysis.get("test_changed")) or (test != planned_test)
    adaptation_note: str | None = None
    assumptions: list[dict[str, Any]] = []
    sensitivity: dict[str, Any] | None = None
    if test == "pearson":
        r, p = stats.pearsonr(x, y)
        r, p = float(r), float(p)
        symbol, name, stat_symbol = "r", "Pearson r", "r"
        ci = _fisher_ci(r, n_total)
        skew_x = _finite(stats.skew(x)) if n_total > 2 else None
        skew_y = _finite(stats.skew(y)) if n_total > 2 else None
        flagged = any(s is not None and abs(s) > 1 for s in (skew_x, skew_y))
        assumptions.append(
            {
                "name": "Linear relationship & influential points",
                "passed": None if not flagged else False,
                "detail": "Review the scatter plot for curvature or extreme points before relying on the linear correlation."
                + (" At least one variable is strongly skewed, so a rank correlation is also reported." if flagged else ""),
            }
        )
        if flagged:
            rho, sp = stats.spearmanr(x, y)
            sensitivity = {
                "test": "spearman",
                "label": TEST_LABELS["spearman"],
                "statistic": _r(rho),
                "p_value": _clean_p(sp),
                "note": "Rank-based sensitivity check because at least one variable is strongly skewed.",
            }
    else:
        rho, p = stats.spearmanr(x, y)
        r, p = float(rho), float(p)
        symbol, name, stat_symbol = "ρ", "Spearman ρ", "ρ"
        ci = None
        assumptions.append(
            {
                "name": "Rank correlation",
                "passed": None,
                "detail": "Spearman's ρ captures monotonic relationships and is less sensitive to skew and outliers.",
            }
        )
    if not (math.isfinite(r) and math.isfinite(p)):
        raise StatsError("The correlation returned a non-finite result.")
    direction = "positive" if r > 0 else ("negative" if r < 0 else "zero")
    result: dict[str, Any] = {
        "kind": "correlation",
        "columns": [c1, c2],
        "column_labels": [label_column(c1), label_column(c2)],
        "planned_test": planned_test,
        "test": test,
        "test_label": TEST_LABELS[test],
        "test_changed": test_changed,
        "adaptation_note": adaptation_note,
        "statistic": _r(r, 6),
        "p_value": _clean_p(p),
        "df": n_total - 2,
        "n": n_total,
        "ci": ci,
        "direction": direction,
        "effect": {
            "name": name,
            "symbol": stat_symbol,
            "value": _r(r, 4),
            "magnitude": _magnitude(r, (0.1, 0.3, 0.5)),
        },
        "assumptions": assumptions,
        "sensitivity": sensitivity,
        "posthoc": None,
        "question": analysis.get("question") or f"Are {label_column(c1)} and {label_column(c2)} related?",
        "rationale": analysis.get("rationale") or "",
        "origin": analysis.get("origin", "ai"),
    }
    return result


def _bh(pvals: list[float]) -> list[float]:
    """Benjamini–Hochberg adjusted p-values (q-values)."""
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        val = min(prev, pvals[i] * m / rank)
        q[i] = val
        prev = val
    return [min(1.0, max(0.0, x)) for x in q]


def _holm(pvals: list[float]) -> list[float]:
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    prev = 0.0
    for rank_idx, i in enumerate(order):
        val = (m - rank_idx) * pvals[i]
        prev = max(prev, val)
        adj[i] = min(1.0, prev)
    return adj


def _test_title(t: dict[str, Any]) -> str:
    if t["kind"] == "group":
        return f"{t['outcome_label']} by {t['group_label']}"
    if t["kind"] == "association":
        return f"{t['column_labels'][0]} vs. {t['column_labels'][1]}"
    return f"{t['column_labels'][0]} vs. {t['column_labels'][1]}"


def _stat_display(t: dict[str, Any]) -> str:
    kind, test = t["kind"], t["test"]
    s = _signed(float(t["statistic"]), 2)
    if test in {"welch_t", "student_t"}:
        return f"t({_df_text(t.get('df'))}) = {s}"
    if test == "mann_whitney":
        return f"U = {float(t['statistic']):,.1f}"
    if test == "anova":
        df = t.get("df") or [None, None]
        return f"F({df[0]}, {df[1]}) = {s}"
    if test == "kruskal_wallis":
        return f"H({_df_text(t.get('df'))}) = {s}"
    if test == "chi_square":
        return f"χ²({_df_text(t.get('df'))}) = {s}"
    if test == "fisher_exact":
        return f"OR = {_signed(float(t['statistic']), 2)}"
    if test == "pearson":
        return f"r({_df_text(t.get('df'))}) = {s}"
    if test == "spearman":
        return f"ρ({_df_text(t.get('df'))}) = {s}"
    return s


def _effect_display(t: dict[str, Any]) -> str:
    eff = t.get("effect") or {}
    value = eff.get("value")
    if value is None:
        return "Effect size not estimable"
    symbol = eff.get("symbol") or eff.get("name") or "effect"
    magnitude = eff.get("magnitude") or ""
    if symbol in {"d", "r", "r_rb"}:
        val = _signed(float(value), 2)
    else:
        val = f"{float(value):.3f}".rstrip("0").rstrip(".")
    return f"{symbol} = {val}" + (f" ({magnitude})" if magnitude else "")


def _join_labels(labels: list[str]) -> str:
    if len(labels) <= 2:
        return " and ".join(labels)
    return ", ".join(labels[:-1]) + ", and " + labels[-1]


def _summary_for(t: dict[str, Any]) -> str:
    q = float(t["q_value"])
    p = float(t["p_value"])
    pp = _p_phrase(p)
    qp = _p_phrase(q, "q")
    sig = t["significant"]
    stat = t["statistic_display"]
    if t["kind"] == "group":
        outcome = t["outcome_label"]
        grp = t["group_label"]
        groups = t["groups"]
        k = len(groups)
        test = t["test"]
        if test in {"welch_t", "student_t"}:
            a, b = groups[0], groups[1]
            diff = float(t["mean_difference"])
            ci = t.get("ci") or [None, None]
            dval = t["effect"].get("value")
            dtext = (
                f"Cohen's d = {_signed(float(dval), 2)} ({t['effect']['magnitude']})"
                if dval is not None
                else "Cohen's d not estimable"
            )
            lead = (
                f"{outcome} was {'lower' if diff < 0 else 'higher'} in {a['label']} than in {b['label']}"
                if sig
                else f"{outcome} did not differ significantly between {a['label']} and {b['label']}"
            )
            return (
                f"{lead} ({_smart(a['mean'])} vs {_smart(b['mean'])}; mean difference {_smart(diff)}, "
                f"95% CI {_smart(ci[0])} to {_smart(ci[1])}; {t['test_label']}, {stat}; {pp}; {qp}; {dtext})."
            )
        if test == "mann_whitney":
            a, b = groups[0], groups[1]
            rb = t["effect"].get("value")
            rb_text = (
                f"rank-biserial r = {_signed(float(rb), 2)}"
                if rb is not None
                else "rank-biserial r not estimable"
            )
            if sig:
                lead = (
                    f"{outcome} tended to be higher in {a['label']} than in {b['label']}"
                    if rb is not None and rb > 0
                    else f"{outcome} tended to be lower in {a['label']} than in {b['label']}"
                )
            else:
                lead = f"No statistically significant difference in {outcome} between {a['label']} and {b['label']} was detected"
            return (
                f"{lead} (median {_smart(a['median'])} vs {_smart(b['median'])}; median difference "
                f"{_smart(t.get('median_difference'))}; {t['test_label']}, {stat}; {pp}; {qp}; {rb_text})."
            )
        means = [float(g["mean"]) for g in groups]
        low_i = int(np.argmin(means))
        high_i = int(np.argmax(means))
        if sig:
            lead = (
                f"{outcome} differed across {grp} groups ({_join_labels([g['label'] for g in groups])}); "
                f"means ranged from {_smart(means[low_i])} ({groups[low_i]['label']}) to "
                f"{_smart(means[high_i])} ({groups[high_i]['label']})"
            )
        else:
            lead = (
                f"No statistically significant difference in {outcome} across {grp} groups was detected "
                f"({_join_labels([g['label'] for g in groups])})"
            )
        ev = t["effect"]
        ev_text = (
            f"{ev['symbol']} = {float(ev['value']):.3f} ({ev['magnitude']})"
            if ev.get("value") is not None
            else "effect size not estimable"
        )
        extra = ""
        if sig and t.get("posthoc"):
            ph = t["posthoc"]
            extra = f" Holm-adjusted pairwise comparisons were significant for {ph['n_significant']} of {len(ph['comparisons'])} pairs."
        return f"{lead} ({t['test_label']}, {stat}; {pp}; {qp}; {ev_text}).{extra}"
    if t["kind"] == "association":
        c1, c2 = t["column_labels"]
        ev = t["effect"]
        ev_text = (
            f"Cramér's V = {float(ev['value']):.3f} ({ev['magnitude']})"
            if ev.get("value") is not None
            else "Cramér's V not estimable"
        )
        if sig:
            lead = f"{c1} and {c2} were significantly associated"
        else:
            lead = f"No statistically significant association between {c1} and {c2} was detected"
        return f"{lead} ({t['test_label']}, {stat}; n = {t['n']:,}; {pp}; {qp}; {ev_text})."
    c1, c2 = t["column_labels"]
    ev = t["effect"]
    r_val = float(t["statistic"])
    direction = "positive" if r_val > 0 else "negative"
    ev_text = f"{ev['symbol']} = {_signed(r_val, 2)} ({ev['magnitude']})"
    ci_text = ""
    if t.get("ci"):
        ci_text = f"; 95% CI {_signed(float(t['ci'][0]), 2)} to {_signed(float(t['ci'][1]), 2)}"
    if sig:
        if t["test"] == "pearson":
            lead = f"{c1} had a {ev['magnitude']} {direction} linear correlation with {c2}"
        else:
            lead = f"{c1} had a {ev['magnitude']} {direction} monotonic relationship with {c2}"
    else:
        kind_text = "linear" if t["test"] == "pearson" else "monotonic"
        lead = f"No statistically significant {kind_text} relationship between {c1} and {c2} was detected"
    return f"{lead} ({t['test_label']}, {stat}; n = {t['n']:,}{ci_text}; {pp}; {qp}; {ev_text})."


def _build_correlations(
    df: pd.DataFrame,
    profile: dict[str, Any],
    roles: dict[str, dict[str, str]],
    tests: list[dict[str, Any]],
) -> dict[str, Any]:
    meta = {c["name"]: c for c in profile["columns"]}
    used: list[str] = []
    for t in tests:
        if t["kind"] == "group":
            used.append(t["outcome"])
        elif t["kind"] == "correlation":
            used.extend(t["columns"])
    eligible = []
    for c in profile["columns"]:
        name = c["name"]
        if (
            c["kind"] == "numeric"
            and not c.get("constant")
            and not c.get("identifier_suspect")
            and roles.get(name, {}).get("role") not in EXCLUDED_ROLES
            and len(df) - int(c.get("missing", 0)) >= 3
        ):
            eligible.append(name)
    ordered = [c for c in used if c in eligible]
    ordered = list(dict.fromkeys(ordered))
    others = [c for c in eligible if c not in ordered]
    cols = (ordered + others)[:8]
    if len(cols) < 2:
        return {"method": "Pearson", "columns": [], "matrix": [], "note": "Fewer than two analysable numeric columns."}
    numeric = df[cols].apply(pd.to_numeric, errors="coerce")
    matrix: list[list[float | None]] = []
    for i, c1 in enumerate(cols):
        row: list[float | None] = []
        for j, c2 in enumerate(cols):
            if i == j:
                row.append(1.0)
                continue
            pair = numeric[[c1, c2]].dropna()
            if len(pair) < 3:
                row.append(None)
            else:
                r = pair[c1].corr(pair[c2])
                row.append(_r(r, 4))
        matrix.append(row)
    ordered_meta = [{"name": c, "label": label_column(c)} for c in cols]
    return {
        "method": "Pearson",
        "columns": ordered_meta,
        "matrix": matrix,
        "note": f"Pairwise-complete Pearson correlations for {len(cols)} numeric measures (up to 8 shown).",
    }


def _numeric_choices_for_distributions(
    profile: dict[str, Any], roles: dict[str, dict[str, str]], tests: list[dict[str, Any]]
) -> list[str]:
    meta = {c["name"]: c for c in profile["columns"]}
    eligible = [
        c["name"]
        for c in profile["columns"]
        if c["kind"] == "numeric"
        and not c.get("constant")
        and not c.get("identifier_suspect")
        and roles.get(c["name"], {}).get("role") not in EXCLUDED_ROLES
        and len(profile["columns"]) > 0
    ]
    used: list[str] = []
    for t in tests:
        if t["kind"] == "group" and t["outcome"] in eligible:
            used.append(t["outcome"])
        elif t["kind"] == "correlation":
            used.extend([c for c in t["columns"] if c in eligible])
    ordered = list(dict.fromkeys(used))
    for c in eligible:
        if c not in ordered:
            ordered.append(c)
    return ordered[:4]


def _build_chart_specs(
    tests: list[dict[str, Any]],
    correlations: dict[str, Any],
    profile: dict[str, Any],
    roles: dict[str, dict[str, str]],
) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    def add(spec: dict[str, Any], test: dict[str, Any] | None = None) -> None:
        spec["id"] = f"chart-{len(specs) + 1}"
        if test is not None:
            spec["test_id"] = test["id"]
            test["chart_id"] = spec["id"]
        specs.append(spec)

    group_tests = [t for t in tests if t["kind"] == "group"][:2]
    for t in group_tests:
        add(
            {
                "kind": "box",
                "title": t["title"],
                "subtitle": f"{t['test_label']} · {t['q_display']} · n = {t['n']:,}",
                "outcome": t["outcome"],
                "group": t["group"],
                "outcome_label": t["outcome_label"],
                "group_label": t["group_label"],
                "test_index": t["index"],
                "caption": f"Distribution of {t['outcome_label']} across {t['group_label']} groups. Points show individual observations when n ≤ 600; white diamonds mark group means.",
            },
            t,
        )
    corr_tests = [t for t in tests if t["kind"] == "correlation"][:2]
    for t in corr_tests:
        add(
            {
                "kind": "scatter",
                "title": t["title"],
                "subtitle": f"{t['test_label']} · {t['q_display']} · n = {t['n']:,}",
                "x": t["columns"][0],
                "y": t["columns"][1],
                "x_label": t["column_labels"][0],
                "y_label": t["column_labels"][1],
                "stat_symbol": t["effect"]["symbol"],
                "stat_value": t["statistic"],
                "test_index": t["index"],
                "caption": f"Scatter plot of {t['column_labels'][0]} against {t['column_labels'][1]} with a fitted least-squares line. Correlation is not causation; inspect for curvature and outliers.",
            },
            t,
        )
    assoc_tests = [t for t in tests if t["kind"] == "association"][:2]
    for t in assoc_tests:
        add(
            {
                "kind": "association",
                "title": t["title"],
                "subtitle": f"{t['test_label']} · {t['q_display']} · n = {t['n']:,}",
                "columns": t["columns"],
                "column_labels": t["column_labels"],
                "test_index": t["index"],
                "caption": f"Row-wise composition of {t['column_labels'][0]} by {t['column_labels'][1]}. Each bar totals 100%.",
            },
            t,
        )
    numeric_cols = _numeric_choices_for_distributions(profile, roles, tests)
    if numeric_cols:
        add(
            {
                "kind": "distributions",
                "title": "Where the values sit",
                "subtitle": "Histograms of the main numeric measures · dashed line = mean, solid line = median",
                "columns": numeric_cols,
                "column_labels": [label_column(c) for c in numeric_cols],
                "caption": "Histograms of numeric measures used in this report. Dashed teal lines mark means; solid coral lines mark medians.",
            }
        )
    if len(correlations.get("columns", [])) >= 2:
        add(
            {
                "kind": "heatmap",
                "title": "Correlation map",
                "subtitle": "Pearson r across numeric measures · pairwise complete observations",
                "columns": [c["name"] for c in correlations["columns"]],
                "labels": [c["label"] for c in correlations["columns"]],
                "caption": "Pearson correlation coefficients. Teal indicates a positive relationship, coral a negative one; the diagonal is always 1.",
            }
        )
    return specs


def run_analysis(
    df: pd.DataFrame,
    profile: dict[str, Any],
    plan: dict[str, Any],
    *,
    raw_rows: int,
    raw_columns: int,
    cleaning_actions: list[dict[str, Any]],
    file_name: str,
    alpha: float = ALPHA,
) -> dict[str, Any]:
    """Run the validated plan and return all statistical report content."""
    roles = plan.get("roles", {})
    meta_cols = {c["name"]: c for c in profile["columns"]}
    cleaned_rows, cleaned_cols = int(len(df)), int(len(df.columns))
    warnings_list: list[str] = []

    # ---------------- Descriptive statistics ----------------
    numeric_desc: list[dict[str, Any]] = []
    categorical_desc: list[dict[str, Any]] = []
    datetime_desc: list[dict[str, Any]] = []
    data_dictionary: list[dict[str, Any]] = []
    planned = plan.get("analyses", [])
    used_outcomes = {
        a["columns"][0] for a in planned if a.get("kind") == "group" and a.get("columns")
    }
    used_groups = {
        a["group"] for a in planned if a.get("kind") == "group" and a.get("group")
    }
    for c in profile["columns"]:
        name, kind = c["name"], c["kind"]
        role = roles.get(name, {}).get("role", "ignore")
        role_reason = _role_reason(name, kind, role, c, used_outcomes, used_groups)
        data_dictionary.append(
            {
                "name": name,
                "label": label_column(name),
                "kind": kind,
                "role": role,
                "role_label": ROLE_LABELS.get(role, role),
                "role_reason": role_reason,
                "role_source": roles.get(name, {}).get("source", "rule"),
                "unique": int(c.get("unique", 0)),
                "missing": int(c.get("missing", 0)),
                "missing_pct": float(c.get("missing_pct", 0)),
            }
        )
        series = df[name]
        if kind == "numeric" and role not in {"identifier", "text", "datetime"}:
            s = pd.to_numeric(series, errors="coerce").dropna()
            if not len(s):
                continue
            q1, median, q3 = [float(x) for x in np.percentile(s, [25, 50, 75])]
            mean, sd = float(s.mean()), float(s.std(ddof=1)) if len(s) > 1 else None
            numeric_desc.append(
                {
                    "column": name,
                    "label": label_column(name),
                    "role": role,
                    "n": int(len(s)),
                    "missing": int(series.isna().sum()),
                    "missing_pct": _r(100 * series.isna().mean(), 2),
                    "mean": _r(mean, 6),
                    "median": _r(median, 6),
                    "std": _r(sd, 6),
                    "min": _r(s.min(), 6),
                    "q1": _r(q1, 6),
                    "q3": _r(q3, 6),
                    "max": _r(s.max(), 6),
                    "iqr": _r(q3 - q1, 6),
                    "skewness": _r(s.skew(), 4) if len(s) > 2 else None,
                    "cv_pct": _r(100 * sd / abs(mean), 2) if sd is not None and abs(mean) > 1e-12 else None,
                }
            )
        elif kind == "categorical" and role not in {"identifier", "text", "datetime"}:
            s = series.dropna().astype("string").str.strip()
            if not len(s):
                continue
            counts = s.value_counts()
            top = counts.head(8)
            top_levels = [
                {"value": _to_text(v), "count": int(n), "share_pct": _r(100 * n / len(s), 1)}
                for v, n in top.items()
            ]
            categorical_desc.append(
                {
                    "column": name,
                    "label": label_column(name),
                    "role": role,
                    "n": int(len(s)),
                    "missing": int(series.isna().sum()),
                    "missing_pct": _r(100 * series.isna().mean(), 2),
                    "unique": int(counts.size),
                    "mode": _to_text(counts.index[0]),
                    "mode_pct": _r(100 * int(counts.iloc[0]) / len(s), 1),
                    "top_levels": top_levels,
                }
            )
        elif kind == "datetime" and role not in {"identifier", "ignore"}:
            parsed = pd.to_datetime(series.dropna(), errors="coerce", format="mixed").dropna()
            datetime_desc.append(
                {
                    "column": name,
                    "label": label_column(name),
                    "role": role,
                    "n": int(len(parsed)),
                    "missing": int(series.isna().sum()),
                    "missing_pct": _r(100 * series.isna().mean(), 2),
                    "min": parsed.min().strftime("%Y-%m-%d") if len(parsed) else None,
                    "max": parsed.max().strftime("%Y-%m-%d") if len(parsed) else None,
                }
            )

    # ---------------- Inferential tests ----------------
    tests: list[dict[str, Any]] = []
    skipped: list[str] = []
    for analysis in plan.get("analyses", []):
        try:
            if analysis["kind"] == "group":
                if analysis["columns"][0] not in df.columns or analysis["group"] not in df.columns:
                    raise StatsError("A planned column was removed during cleaning.")
                t = _compute_group(df, analysis, meta_cols)
            elif analysis["kind"] == "association":
                if any(c not in df.columns for c in analysis["columns"]):
                    raise StatsError("A planned column was removed during cleaning.")
                t = _compute_association(df, analysis)
            elif analysis["kind"] == "correlation":
                if any(c not in df.columns for c in analysis["columns"]):
                    raise StatsError("A planned column was removed during cleaning.")
                t = _compute_correlation(df, analysis)
            else:
                raise StatsError("Unsupported analysis kind.")
            tests.append(t)
        except Exception as exc:
            skipped.append(f"{analysis.get('kind', 'analysis')} on {', '.join(analysis.get('columns', []))}: {exc}")

    # Benjamini–Hochberg across the planned tests that were successfully computed.
    pvals = [float(t["p_value"]) for t in tests]
    qvals = _bh(pvals) if pvals else []
    for idx, (t, q) in enumerate(zip(tests, qvals), start=1):
        t["index"] = idx
        t["id"] = f"T{idx}"
        t["q_value"] = _clean_p(q)
        t["significant"] = bool(q < alpha)
        t["title"] = _test_title(t)
        t["statistic_display"] = _stat_display(t)
        t["effect_display"] = _effect_display(t)
        t["p_display"] = _p_phrase(float(t["p_value"]))
        t["q_display"] = _p_phrase(float(t["q_value"]), "q")
        t["summary"] = _summary_for(t)
        t["significance_label"] = "Significant" if t["significant"] else "Not significant"
        # Pairwise follow-ups only make sense when the omnibus test is significant.
        if not t["significant"]:
            t["posthoc"] = None

    significant_tests = [t for t in tests if t["significant"]]
    significant_tests.sort(key=lambda t: (float(t["q_value"]), t["index"]))
    findings = [
        {
            "test_id": t["id"],
            "index": t["index"],
            "title": t["title"],
            "summary": t["summary"],
            "test_label": t["test_label"],
            "p_display": t["p_display"],
            "q_display": t["q_display"],
            "effect_display": t["effect_display"],
            "kind": t["kind"],
            "chart_id": t.get("chart_id"),
        }
        for t in significant_tests
    ]
    correlations = _build_correlations(df, profile, roles, tests)
    chart_specs = _build_chart_specs(tests, correlations, profile, roles)

    # ---------------- Narrative ----------------
    rows_removed = max(0, int(raw_rows) - cleaned_rows)
    cols_removed = max(0, int(raw_columns) - cleaned_cols)
    cleaning_sentence = ""
    if rows_removed or cols_removed:
        bits = []
        if rows_removed:
            bits.append(f"{rows_removed:,} row{'s' if rows_removed != 1 else ''}")
        if cols_removed:
            bits.append(f"{cols_removed:,} column{'s' if cols_removed != 1 else ''}")
        cleaning_sentence = f"Cleaning removed {' and '.join(bits)} (blank, duplicate, repeated-header, footer, or mostly-missing data) before analysis. "
    else:
        cleaning_sentence = "No rows or columns needed removal during structural cleaning. "
    if tests:
        kind_counts = {
            "group": sum(1 for t in tests if t["kind"] == "group"),
            "association": sum(1 for t in tests if t["kind"] == "association"),
            "correlation": sum(1 for t in tests if t["kind"] == "correlation"),
        }
        parts = []
        if kind_counts["group"]:
            parts.append(f"{kind_counts['group']} group comparison{'s' if kind_counts['group'] != 1 else ''}")
        if kind_counts["association"]:
            parts.append(f"{kind_counts['association']} association test{'s' if kind_counts['association'] != 1 else ''}")
        if kind_counts["correlation"]:
            parts.append(f"{kind_counts['correlation']} correlation{'s' if kind_counts['correlation'] != 1 else ''}")
        test_sentence = f"The analysis plan covers {_join_labels(parts)}. "
        fdr_sentence = (
            f"After Benjamini–Hochberg correction across {len(tests)} planned "
            f"test{'s' if len(tests) != 1 else ''}, {len(findings)} remained significant at q < {alpha:g}."
        )
        if not findings:
            fdr_sentence = (
                f"After Benjamini–Hochberg correction across {len(tests)} planned "
                f"test{'s' if len(tests) != 1 else ''}, none reached the q < {alpha:g} threshold; "
                "the report therefore highlights descriptive patterns rather than confirmed associations."
            )
    else:
        test_sentence = "No eligible inferential test was identified, so the report focuses on data quality and descriptive statistics. "
        fdr_sentence = ""
    planner_sentence = ""
    source = plan.get("source", "ollama")
    if source == "rules":
        planner_sentence = "The local language model was unavailable or not ready, so a transparent rules-based plan was used. "
    elif "fallback" in str(source):
        planner_sentence = "Part of the analysis plan was filled in by a transparent rules-based fallback. "
    overview = (
        f"Lumen examined {int(raw_rows):,} records and {int(raw_columns):,} variables from {file_name}. "
        + cleaning_sentence
        + f"{cleaned_rows:,} records and {cleaned_cols:,} variables remained for analysis. "
        + planner_sentence
        + test_sentence
        + fdr_sentence
    ).strip()

    if findings:
        headline = findings[0]["title"]
        headline_note = f"Top finding by q-value: {findings[0]['summary']}"
    elif tests:
        headline = "No statistically significant findings at the 5% FDR threshold"
        headline_note = "The planned tests did not survive multiple-testing correction. Descriptive results and charts still summarize the data."
    else:
        headline = "A careful first look at the data"
        headline_note = "This dataset supports descriptive statistics; no eligible group or association test was available."

    any_sensitivity = any(t.get("sensitivity") for t in tests)
    any_assumption_flag = any(
        a.get("passed") is False for t in tests for a in (t.get("assumptions") or [])
    )
    caveats = [
        "This is an exploratory analysis of observed associations. It cannot establish causation.",
        "Each test uses complete cases for the variables involved, so missing values can reduce statistical power.",
    ]
    if len(tests) > 1:
        caveats.append(
            f"Benjamini–Hochberg correction controls the false discovery rate across the {len(tests)} planned tests. It does not account for unplanned comparisons."
        )
    else:
        caveats.append(
            "FDR correction was applied across the planned tests; with a single planned test, q equals the raw p-value."
        )
    if any_assumption_flag or any_sensitivity:
        caveats.append(
            "At least one parametric assumption check was flagged. A non-parametric sensitivity result is shown where applicable; weigh it alongside the primary test."
        )
    if source != "ollama":
        caveats.append(
            "The local planner did not produce the full plan for this report. Rule-based selection was used as a fallback."
        )
    caveats.append(
        "An automated plan can miss domain context. Review the chosen comparisons and consult a subject-matter expert before acting on results."
    )

    next_steps: list[str] = []
    if findings:
        next_steps.append("Validate the highlighted relationships in an independent sample before treating them as confirmed.")
    else:
        next_steps.append("Check whether the study is adequately powered and whether the chosen comparisons match your real questions.")
    if any_assumption_flag or any_sensitivity:
        next_steps.append("Inspect the flagged assumption checks and scatter plots; if parametric and rank-based results disagree, favour the assumption-light result.")
    if any(c.get("missing", 0) for c in profile["columns"]):
        next_steps.append("Review whether missing values are random or systematic before generalizing beyond the complete cases.")
    if not next_steps:
        next_steps.append("Read the data dictionary and descriptive tables to put the tests in context.")

    overview_charts = None  # charts are rendered separately; specs travel with the report
    payload: dict[str, Any] = {
        "dataset": {
            "raw_rows": int(raw_rows),
            "raw_columns": int(raw_columns),
            "rows_analyzed": cleaned_rows,
            "columns_analyzed": cleaned_cols,
            "rows_removed": rows_removed,
            "columns_removed": cols_removed,
            "missing_cells": int(df.isna().sum().sum()),
            "total_cells": int(df.shape[0] * df.shape[1]),
            "missing_pct": _r(100 * df.isna().sum().sum() / max(1, df.shape[0] * df.shape[1]), 2),
            "completeness_pct": _r(100 * (1 - df.isna().sum().sum() / max(1, df.shape[0] * df.shape[1])), 2),
            "numeric_columns": sum(1 for c in profile["columns"] if c["kind"] == "numeric"),
            "categorical_columns": sum(1 for c in profile["columns"] if c["kind"] == "categorical"),
        },
        "cleaning": {"actions": cleaning_actions, "rows_removed": rows_removed, "columns_removed": cols_removed},
        "data_dictionary": data_dictionary,
        "descriptives": {
            "numeric": numeric_desc,
            "categorical": categorical_desc,
            "datetime": datetime_desc,
        },
        "tests": tests,
        "significance": {
            "alpha": alpha,
            "correction": "Benjamini–Hochberg false discovery rate",
            "n_tests": len(tests),
            "n_significant": len(findings),
            "n_skipped": len(skipped),
        },
        "findings": findings,
        "correlations": correlations,
        "chart_specs": chart_specs,
        "narrative": {
            "overview": overview,
            "headline": headline,
            "headline_note": headline_note,
            "caveats": caveats,
            "next_steps": next_steps,
        },
        "warnings": warnings_list + [f"Skipped {s}" for s in skipped],
    }
    return payload
