"""Ollama planning client, plan validation, and a deterministic fallback.

The language model never computes reported statistics. It classifies columns
and proposes analyses; Python validates every proposal against the profiled
columns before the statistical engine runs it.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from .config import (
    LLM_TIMEOUT_SECONDS,
    MODEL_PREFERENCE,
    OLLAMA_HOST,
    OLLAMA_MODEL,
)
from .ingest import is_group_eligible


class LLMError(RuntimeError):
    """The local model could not produce a usable plan."""


ALLOWED_ROLES = {"outcome", "group", "covariate", "identifier", "datetime", "ignore"}
EXCLUDED_ROLES = {"identifier", "datetime", "ignore", "text"}
MAX_ANALYSES = 6

SYSTEM_PROMPT = """You are Lumen's statistical analysis planner. You classify columns by role and fill four analysis slots by choosing candidate_id values from the supplied candidate_analyses menu.

You cannot see raw rows and must not invent statistics or results. Use only facts in the supplied profile. Think about what a careful analyst would compare, not about maximizing p-values.

How the candidate menu works:
- Each candidate has an id such as G3, A2, or C5, a kind ("group", "association", or "correlation"), its columns/group, and test_options.
- You MUST choose by candidate_id. Never invent ids or column names. Set candidate_id to "" to skip a slot only when no candidate of that kind exists (or, for secondary_group, when no candidate with a different grouping column exists).

Fill these slots:
1. primary_group: REQUIRED when any group candidate exists. Choose one candidate of kind "group". Pick the most substantively important comparison: usually the study's main outcome compared across its main factor (treatment, arm, exposure, condition, species, etc.). Prefer a clinical or biological measurement as the outcome; do NOT make a demographic descriptor like age the outcome when health measurements are available. For 2 groups use welch_t by default; use mann_whitney only when the outcome's absolute skew is clearly above 1 or the range pattern suggests strong outliers; use student_t only when variances look similar. For 3+ groups use anova by default and kruskal_wallis only for strong skew or clear outliers (absolute skew well above 1). Mild skew (for example -0.3) is not a reason to switch to a rank test.
2. secondary_group: Choose a group candidate whose "group" column is DIFFERENT from primary_group's. Prefer another meaningful outcome (again, not age by sex). Use candidate_id "" only when no candidate with a different group column exists.
3. association: Choose one candidate of kind "association". Prefer a clinical event, outcome, complication, or status paired with a treatment or exposure rather than two baseline demographics (for example, prefer treatment vs adverse_event over sex vs treatment). Use candidate_id "" when no association candidate exists.
4. correlations: The array must contain at least one entry. Choose 1 or 2 distinct candidates of kind "correlation" whenever any correlation candidate exists (use pearson when both variables have absolute skew below 1; use spearman for stronger skew or monotonic non-linear relationships). Prefer pairs built around a primary clinical measurement (for example, systolic and diastolic blood pressure, or a measurement and its related physiological variable); do not default to correlating age with everything. Only if the menu contains no correlation candidate at all, return one entry with candidate_id "".

Hard constraints:
- Never use the same candidate twice. Use at most one group candidate per grouping column. Fill group slots only with group candidates, the association slot only with an association candidate, and correlation slots only with correlation candidates.
- Choose candidate_id from the menu exactly. If a slot has no suitable candidate, use "" (or [] for correlations) and explain briefly.
- Pick one or two correlations connecting meaningful numeric measures (for example, a primary outcome and a related physiological measure).
- Prefer the strongest, most distinct questions; do not choose several outcomes for the same grouping factor.

Column roles:
- outcome and covariate are for numeric measures. group is for categorical factors (or discrete numeric codes with few levels). identifier, datetime, and ignore are excluded from testing. Mark meaningful numeric measurements as outcome (several outcomes are allowed). Mark categorical factors as group; mark record ids as identifier, constants/free text/mostly-missing as ignore.

Cleaning rules:
- drop_footer_rows: true only when suspected_footer_rows > 0 and the examples are clearly totals/summary rows rather than observations.
- drop_sparse_columns: true when one or more columns are at least 50% missing; false otherwise. (Sparse columns remain excluded from tests either way.)

In "focus", write one concise sentence about the analytical focus, using only the profile's facts. In "planner_note", write one short factual sentence about structure; never state findings, p-values, effect sizes, or claims about footer/sparse columns that contradict the profile. Return only the JSON object required by the schema."""

_GROUP_SLOT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidate_id": {"type": "string"},
        "test": {
            "type": "string",
            "enum": ["welch_t", "student_t", "mann_whitney", "anova", "kruskal_wallis"],
        },
        "rationale": {"type": "string"},
    },
    "required": ["candidate_id", "test", "rationale"],
    "additionalProperties": False,
}

PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "focus": {"type": "string"},
        "planner_note": {"type": "string"},
        "column_roles": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "column": {"type": "string"},
                    "role": {
                        "type": "string",
                        "enum": [
                            "outcome",
                            "group",
                            "covariate",
                            "identifier",
                            "datetime",
                            "ignore",
                        ],
                    },
                    "reason": {"type": "string"},
                },
                "required": ["column", "role", "reason"],
                "additionalProperties": False,
            },
        },
        "cleaning": {
            "type": "object",
            "properties": {
                "drop_footer_rows": {"type": "boolean"},
                "drop_sparse_columns": {"type": "boolean"},
            },
            "required": ["drop_footer_rows", "drop_sparse_columns"],
            "additionalProperties": False,
        },
        "primary_group": _GROUP_SLOT_SCHEMA,
        "secondary_group": _GROUP_SLOT_SCHEMA,
        "association": {
            "type": "object",
            "properties": {
                "candidate_id": {"type": "string"},
                "rationale": {"type": "string"},
            },
            "required": ["candidate_id", "rationale"],
            "additionalProperties": False,
        },
        "correlations": {
            "type": "array",
            "minItems": 1,
            "maxItems": 2,
            "items": {
                "type": "object",
                "properties": {
                    "candidate_id": {"type": "string"},
                    "test": {
                        "type": "string",
                        "enum": ["pearson", "spearman"],
                    },
                    "rationale": {"type": "string"},
                },
                "required": ["candidate_id", "test", "rationale"],
                "additionalProperties": False,
            },
        },
    },
    "required": [
        "focus",
        "planner_note",
        "column_roles",
        "cleaning",
        "primary_group",
        "secondary_group",
        "association",
        "correlations",
    ],
    "additionalProperties": False,
}

TEST_ALIASES = {
    "welch": "welch_t",
    "welch_t": "welch_t",
    "welch_t_test": "welch_t",
    "welchs_t_test": "welch_t",
    "welch_t_test_unequal_variances": "welch_t",
    "t_test": "welch_t",
    "t_test_welch": "welch_t",
    "student": "student_t",
    "student_t": "student_t",
    "student_t_test": "student_t",
    "students_t_test": "student_t",
    "independent_t_test": "student_t",
    "mann_whitney": "mann_whitney",
    "mann_whitney_u": "mann_whitney",
    "mannwhitney": "mann_whitney",
    "mann_whitney_u_test": "mann_whitney",
    "wilcoxon_rank_sum": "mann_whitney",
    "wilcoxon": "mann_whitney",
    "anova": "anova",
    "one_way_anova": "anova",
    "oneway_anova": "anova",
    "f_test": "anova",
    "kruskal": "kruskal_wallis",
    "kruskal_wallis": "kruskal_wallis",
    "kruskal_wallis_test": "kruskal_wallis",
    "kruskal_wallis_h_test": "kruskal_wallis",
    "chi_square": "chi_square",
    "chi_squared": "chi_square",
    "chi2": "chi_square",
    "chisquare": "chi_square",
    "chi_square_test": "chi_square",
    "pearson": "pearson",
    "pearson_r": "pearson",
    "pearson_correlation": "pearson",
    "spearman": "spearman",
    "spearman_rho": "spearman",
    "spearman_rank": "spearman",
    "spearman_correlation": "spearman",
}


def _http_json(
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 6.0,
) -> dict[str, Any]:
    url = f"{OLLAMA_HOST}{path}"
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        raise LLMError(f"Ollama returned HTTP {exc.code}: {body[:300]}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LLMError(f"Could not reach Ollama at {OLLAMA_HOST}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise LLMError("Ollama returned a non-JSON response.") from exc


def list_models(timeout: float = 3.0) -> list[str]:
    data = _http_json("/api/tags", timeout=timeout)
    names = []
    for item in data.get("models", []) or []:
        name = item.get("name") or item.get("model")
        if name:
            names.append(str(name))
    return names


def choose_model(available: list[str] | None = None) -> str | None:
    if OLLAMA_MODEL:
        return OLLAMA_MODEL
    if available is None:
        available = list_models()
    for candidate in MODEL_PREFERENCE:
        if candidate in available:
            return candidate
    # Accept an installed tag of a preferred family (e.g. "qwen3.5:2b-instruct").
    for candidate in MODEL_PREFERENCE:
        family = candidate.split(":")[0]
        for installed in available:
            if installed.split(":")[0] == family:
                return installed
    return None


def ollama_status() -> dict[str, Any]:
    """Cheap health check for the UI and report metadata."""
    try:
        available = list_models(timeout=3.0)
    except LLMError as exc:
        return {
            "reachable": False,
            "ready": False,
            "model": None,
            "available_models": [],
            "error": str(exc),
        }
    model = choose_model(available)
    ready = bool(model and model in available)
    return {
        "reachable": True,
        "ready": ready,
        "model": model,
        "available_models": available,
        "error": None
        if ready
        else (
            f"Model {OLLAMA_MODEL!r} is not installed."
            if OLLAMA_MODEL
            else "No preferred small model is installed. Run: ollama pull qwen3.5:2b"
        ),
    }


def _compact_profile(profile: dict[str, Any]) -> dict[str, Any]:
    columns: list[dict[str, Any]] = []
    for c in profile["columns"]:
        item = {
            "name": c["name"],
            "kind": c["kind"],
            "identifier_suspect": c.get("identifier_suspect", False),
            "missing_pct": c.get("missing_pct", 0),
            "unique": c.get("unique", 0),
            "constant": c.get("constant", False),
            "n_valid": int(profile["shape"]["rows"]) - int(c.get("missing", 0)),
        }
        if c["kind"] == "numeric":
            for key in ("min", "median", "mean", "max", "std", "skew", "numeric_type"):
                if c.get(key) is not None:
                    item[key] = c[key]
        if c.get("levels"):
            item["levels"] = [
                {"value": lv["value"], "count": lv["count"]}
                for lv in c["levels"][:8]
            ]
        elif c.get("samples") and c["kind"] == "categorical":
            item["examples"] = c["samples"][:3]
        columns.append(item)
    candidates = []
    for cand in profile.get("candidate_analyses", []):
        entry = {
            "id": cand["id"],
            "kind": cand["kind"],
            "columns": cand["columns"],
            "group": cand.get("group", ""),
            "test_options": cand["test_options"],
        }
        if cand.get("outcome"):
            entry["outcome"] = cand["outcome"]
        if cand.get("group_levels") is not None:
            entry["group_levels"] = cand["group_levels"]
        candidates.append(entry)
    return {
        "rows": profile["shape"]["rows"],
        "columns_count": profile["shape"]["columns"],
        "suspected_footer_rows": profile.get("suspected_footer_rows", 0),
        "footer_row_examples": profile.get("footer_row_examples", []),
        "columns": columns,
        "candidate_analyses": candidates,
    }


def _chat(
    model: str,
    user_payload: dict[str, Any],
    *,
    use_schema: bool = True,
    timeout: float | None = None,
) -> str:
    user_message = (
        "Profile of the uploaded table:\n"
        + json.dumps(user_payload, ensure_ascii=False, separators=(",", ":"))
        + "\n\nReturn the analysis plan as JSON."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0,
            "top_p": 0.8,
            "seed": 7,
            "num_ctx": 8192,
            "num_predict": 1800,
        },
        "keep_alive": "10m",
    }
    if use_schema:
        payload["format"] = PLAN_SCHEMA
    else:
        payload["format"] = "json"
    payload["think"] = False
    try:
        data = _http_json("/api/chat", payload, timeout=timeout or LLM_TIMEOUT_SECONDS)
    except LLMError as exc:
        message = str(exc).lower()
        # Some installed models/builds reject the "think" flag. Retry without it.
        if "think" in message and ("support" in message or "unknown" in message or "invalid" in message):
            payload.pop("think", None)
            data = _http_json("/api/chat", payload, timeout=timeout or LLM_TIMEOUT_SECONDS)
        elif "format" in message or "schema" in message or "grammar" in message:
            payload["format"] = "json"
            data = _http_json("/api/chat", payload, timeout=timeout or LLM_TIMEOUT_SECONDS)
        else:
            raise
    content = (data.get("message") or {}).get("content")
    if not isinstance(content, str) or not content.strip():
        raise LLMError("Ollama returned an empty planning response.")
    return content.strip()


def _parse_json_content(content: str) -> dict[str, Any]:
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
        raise LLMError("The planner's response was not valid JSON.") from exc
    if not isinstance(obj, dict):
        raise LLMError("The planner's response was not a JSON object.")
    return obj


def _ask_planner(model: str, profile: dict[str, Any]) -> dict[str, Any]:
    payload = _compact_profile(profile)
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            raw = _chat(model, payload, use_schema=(attempt == 0))
            return _parse_json_content(raw)
        except LLMError as exc:
            last_error = exc
            # Network/timeout/model errors will not improve on a second call.
            if "HTTP" in str(exc) or "reach" in str(exc):
                raise
    raise last_error or LLMError("The planner did not return a plan.")


def _clean_text(value: Any, fallback: str, limit: int = 400) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        text = fallback
    return text[:limit]


def _default_roles(profile: dict[str, Any]) -> dict[str, dict[str, str]]:
    roles: dict[str, dict[str, str]] = {}
    first_numeric = True
    for c in profile["columns"]:
        name = c["name"]
        kind = c["kind"]
        if c.get("identifier_suspect"):
            role, reason = "identifier", "Looks like a record identifier; kept out of tests."
        elif kind == "datetime":
            role, reason = "datetime", "Date or time field; described but not tested."
        elif kind == "text":
            role, reason = "ignore", "Free-text field; not suitable for standard tests."
        elif c.get("constant"):
            role, reason = "ignore", "Constant column; there is no variation to analyse."
        elif c.get("sparse") or float(c.get("missing_pct") or 0) >= 50:
            role, reason = "ignore", "Mostly missing; too sparse for reliable testing."
        elif kind == "numeric":
            if first_numeric:
                role, reason = "outcome", "Numeric measure available as a primary outcome."
                first_numeric = False
            else:
                role, reason = "covariate", "Additional numeric measure."
        elif is_group_eligible(c):
            role, reason = "group", "Categorical factor with usable group sizes."
        else:
            role, reason = "ignore", "Too many or too few categories for standard tests."
        roles[name] = {"role": role, "reason": reason, "source": "rule"}
    return roles


def _sanitize_role(entry: dict[str, Any], role: str) -> str:
    kind = entry["kind"]
    if entry.get("identifier_suspect"):
        return "identifier"
    if entry.get("sparse") or float(entry.get("missing_pct") or 0) >= 50:
        return "ignore"
    if kind == "datetime":
        return "datetime"
    if kind == "text" or entry.get("constant"):
        return "ignore"
    if role == "ignore":
        return "ignore"
    if role == "identifier":
        return "identifier"
    if role == "datetime":
        return "ignore"
    if kind == "numeric":
        if role == "group":
            return "group" if is_group_eligible(entry) else "covariate"
        if role in {"outcome", "covariate"}:
            return role
        return "covariate"
    # Categorical columns
    if role in {"group", "outcome", "covariate"}:
        return "group" if is_group_eligible(entry) else "ignore"
    return "ignore"


def _normalize_test(raw: Any) -> str | None:
    text = str(raw or "").strip().lower()
    text = text.replace("–", "_").replace("—", "_").replace("-", "_").replace(" ", "_")
    text = text.replace("'", "").replace("’", "")
    text = text.replace("_t_test", "_t_test")  # keep explicit; aliases below handle variants
    return TEST_ALIASES.get(text)


def _canonical_column(value: Any, by_cf: dict[str, str]) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in by_cf.values():
        return text
    return by_cf.get(text.casefold())


def _default_question(analysis: dict[str, Any], profile: dict[str, Any]) -> str:
    kind = analysis["kind"]
    if kind == "group":
        return f"Does {analysis['columns'][0]} differ across {analysis['group']}?"
    if kind == "association":
        return f"Are {analysis['columns'][0]} and {analysis['columns'][1]} associated?"
    return f"Are {analysis['columns'][0]} and {analysis['columns'][1]} related?"


def _validate_one(
    raw: dict[str, Any],
    profile: dict[str, Any],
    roles: dict[str, dict[str, str]],
    by_cf: dict[str, str],
    *,
    default_origin: str = "ai",
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate/repair one proposed analysis. Returns (analysis, rejection)."""
    meta = {c["name"]: c for c in profile["columns"]}
    n_rows = int(profile["shape"]["rows"])
    kind = str(raw.get("kind") or "").strip().lower()
    if kind not in {"group", "association", "correlation"}:
        return None, f"Unsupported analysis kind: {kind!r}."
    columns_raw = raw.get("columns") or []
    if isinstance(columns_raw, str):
        columns_raw = [columns_raw]
    columns: list[str] = []
    for value in columns_raw:
        col = _canonical_column(value, by_cf)
        if col is None:
            return None, f"Unknown column: {value!r}."
        if col not in columns:
            columns.append(col)
    group = _canonical_column(raw.get("group"), by_cf) if raw.get("group") not in (None, "") else None
    test_raw = str(raw.get("test") or "").strip()
    test = _normalize_test(test_raw)
    origin = str(raw.get("origin") or default_origin)
    if origin not in {"ai", "fallback"}:
        origin = default_origin
    question = _clean_text(raw.get("question"), "", 220)
    rationale = _clean_text(raw.get("rationale"), "", 500)

    if kind == "group":
        # Accept the common [outcome, group] shorthand from smaller models.
        if len(columns) == 2 and not group:
            group, columns = columns[1], [columns[0]]
        if len(columns) != 1 or not group:
            return None, "A group comparison needs one numeric outcome and one grouping column."
        outcome, group_col = columns[0], group
        if outcome == group_col:
            return None, "A variable cannot be compared with itself."
        ometa, gmeta = meta.get(outcome), meta.get(group_col)
        if ometa is None or gmeta is None:
            return None, "Group comparison referenced an unknown column."
        if ometa["kind"] != "numeric" or ometa.get("constant") or ometa.get("identifier_suspect"):
            return None, f"{outcome!r} is not an analysable numeric outcome."
        if roles.get(outcome, {}).get("role") in EXCLUDED_ROLES:
            return None, f"{outcome!r} was excluded from testing by its column role."
        if n_rows - int(ometa.get("missing", 0)) < 8:
            return None, f"{outcome!r} has fewer than 8 non-missing values."
        if not is_group_eligible(gmeta) or roles.get(group_col, {}).get("role") in EXCLUDED_ROLES:
            return None, f"{group_col!r} is not a usable grouping factor."
        levels = gmeta.get("levels") or []
        level_count = int(gmeta.get("unique", 0))
        if not (2 <= level_count <= 8):
            return None, f"{group_col!r} needs 2–8 groups."
        if levels and min(int(lv.get("count", 0)) for lv in levels) < 3:
            return None, f"{group_col!r} has a group with fewer than 3 observations."
        if level_count == 2:
            allowed = ["welch_t", "student_t", "mann_whitney"]
            if test not in allowed:
                test = "mann_whitney" if test == "kruskal_wallis" else "welch_t"
        else:
            allowed = ["anova", "kruskal_wallis"]
            if test not in allowed:
                test = "kruskal_wallis" if test == "mann_whitney" else "anova"
        out = {
            "kind": "group",
            "test": test,
            "test_requested": test_raw or test,
            "test_changed": bool(test_raw and _normalize_test(test_raw) != test),
            "columns": [outcome],
            "group": group_col,
            "question": question,
            "rationale": rationale,
            "origin": origin,
        }
        out["question"] = question or _default_question(out, profile)
        if not out["rationale"]:
            out["rationale"] = "A numeric outcome compared across a categorical factor."
        return out, None

    if kind == "association":
        if len(columns) != 2:
            return None, "An association test needs exactly two categorical columns."
        c1, c2 = columns
        if c1 == c2:
            return None, "An association test needs two different columns."
        for col in (c1, c2):
            cmeta = meta[col]
            if cmeta["kind"] != "categorical":
                return None, f"{col!r} is not categorical, so a chi-square association test does not apply."
            if roles.get(col, {}).get("role") in EXCLUDED_ROLES:
                return None, f"{col!r} was excluded from testing by its column role."
            if int(cmeta.get("unique", 0)) < 2 or int(cmeta.get("unique", 0)) > 8:
                return None, f"{col!r} needs 2–8 categories for a reliable chi-square test."
            if n_rows - int(cmeta.get("missing", 0)) < 8:
                return None, f"{col!r} has fewer than 8 non-missing values."
            levels = cmeta.get("levels") or []
            if levels and min(int(lv.get("count", 0)) for lv in levels) < 3:
                return None, f"{col!r} has a category with fewer than 3 observations."
        if test != "chi_square":
            test = "chi_square"
        out = {
            "kind": "association",
            "test": test,
            "test_requested": test_raw or test,
            "test_changed": bool(test_raw and test_raw.lower() not in {"chi_square", "chi_squared", "chi2"}),
            "columns": [c1, c2],
            "group": "",
            "question": question,
            "rationale": rationale,
            "origin": origin,
        }
        out["question"] = question or _default_question(out, profile)
        if not out["rationale"]:
            out["rationale"] = "An association between two categorical variables."
        return out, None

    # correlation
    if len(columns) != 2:
        return None, "A correlation test needs exactly two numeric columns."
    c1, c2 = columns
    if c1 == c2:
        return None, "A correlation needs two different columns."
    for col in (c1, c2):
        cmeta = meta[col]
        if cmeta["kind"] != "numeric" or cmeta.get("constant") or cmeta.get("identifier_suspect"):
            return None, f"{col!r} is not an analysable numeric measure."
        if roles.get(col, {}).get("role") in EXCLUDED_ROLES:
            return None, f"{col!r} was excluded from testing by its column role."
        if n_rows - int(cmeta.get("missing", 0)) < 8:
            return None, f"{col!r} has fewer than 8 non-missing values."
    if test not in {"pearson", "spearman"}:
        test = "pearson"
    out = {
        "kind": "correlation",
        "test": test,
        "test_requested": test_raw or test,
        "test_changed": bool(test_raw and _normalize_test(test_raw) != test),
        "columns": [c1, c2],
        "group": "",
        "question": question,
        "rationale": rationale,
        "origin": origin,
    }
    out["question"] = question or _default_question(out, profile)
    if not out["rationale"]:
        out["rationale"] = "A relationship between two numeric measures."
    return out, None


def _analysis_key(a: dict[str, Any]) -> tuple[Any, ...]:
    kind = a["kind"]
    if kind == "group":
        return ("group", a["columns"][0], a["group"])
    return (kind, tuple(sorted(a["columns"])))


def _fallback_analyses(profile: dict[str, Any], roles: dict[str, dict[str, str]] | None = None) -> list[dict[str, Any]]:
    """Choose a sensible, structurally selected set when the model fails.

    Fallback selection intentionally avoids ranking tests by observed p-values,
    which would invalidate the FDR correction.
    """
    allowed = set(EXCLUDED_ROLES)
    selected: list[dict[str, Any]] = []
    candidates = profile.get("candidate_analyses", [])

    def is_available(col: str) -> bool:
        if roles is None:
            return True
        return roles.get(col, {}).get("role") not in allowed

    def clean(c: dict[str, Any]) -> bool:
        return all(is_available(col) for col in c.get("columns", [])) and (
            not c.get("group") or is_available(c["group"])
        )

    # Group comparisons: prefer balanced binary factors and floating-point outcomes,
    # then diversify across grouping columns and outcomes.
    by_name = {c["name"]: c for c in profile["columns"]}
    group_candidates = [c for c in candidates if c["kind"] == "group" and clean(c)]
    group_order = {id(c): i for i, c in enumerate(group_candidates)}

    def group_score(c: dict[str, Any]) -> tuple[Any, ...]:
        g = by_name[c["group"]]
        levels = g.get("levels") or []
        if levels:
            shares = [lv["count"] / max(1, sum(x["count"] for x in levels)) for lv in levels]
            balance = min(shares) if shares else 0
        else:
            balance = 0
        return (
            int(g["unique"]),  # binary first
            round(-balance, 3),
            # The curated menu already orders meaningful clinical outcomes
            # ahead of demographics, so preserve that order within a factor.
            group_order[id(c)],
        )

    group_candidates.sort(key=group_score)
    used_groups: set[str] = set()
    used_outcomes: set[str] = set()
    for c in group_candidates:
        if len(selected) >= 2:
            break
        if c["group"] in used_groups:
            continue
        if c["outcome"] in used_outcomes and len(group_candidates) > 2:
            continue
        y = by_name[c["outcome"]]
        two = int(by_name[c["group"]]["unique"]) == 2
        skew = abs(float(y.get("skew") or 0))
        if two:
            test = "mann_whitney" if skew > 1.25 else "welch_t"
        else:
            test = "kruskal_wallis" if skew > 1.25 else "anova"
        selected.append(
            {
                "kind": "group",
                "test": test,
                "test_requested": "",
                "test_changed": False,
                "columns": [c["outcome"]],
                "group": c["group"],
                "question": f"Does {c['outcome']} differ across {c['group']}?",
                "rationale": "Rule-based choice: a numeric measure with a usable grouping factor."
                + (" Distribution shape suggested a rank-based test." if test in {"mann_whitney", "kruskal_wallis"} else ""),
                "origin": "fallback",
            }
        )
        used_groups.add(c["group"])
        used_outcomes.add(c["outcome"])

    # Association: prefer a categorical outcome-like column paired with a binary factor.
    assoc_candidates = [c for c in candidates if c["kind"] == "association" and clean(c)]
    outcome_hints = ("event", "outcome", "status", "result", "response", "adverse", "diagnosis")

    def assoc_score(c: dict[str, Any]) -> tuple[Any, ...]:
        c1, c2 = (by_name[x] for x in c["columns"])
        hint = any(h in x["name"].lower() for x in (c1, c2) for h in outcome_hints)
        return (
            0 if hint else 1,
            abs(int(c1["unique"]) - 2) + abs(int(c2["unique"]) - 2),
            profile["columns"].index(c1),
            profile["columns"].index(c2),
        )

    if assoc_candidates:
        c = min(assoc_candidates, key=assoc_score)
        selected.append(
            {
                "kind": "association",
                "test": "chi_square",
                "test_requested": "",
                "test_changed": False,
                "columns": c["columns"],
                "group": "",
                "question": f"Are {c['columns'][0]} and {c['columns'][1]} associated?",
                "rationale": "Rule-based choice: an association between two categorical variables.",
                "origin": "fallback",
            }
        )

    # Correlations: prefer two continuous measures and avoid reusing the same pair.
    corr_candidates = [c for c in candidates if c["kind"] == "correlation" and clean(c)]
    used_cols: set[str] = set()
    for c in corr_candidates:
        if len(selected) >= 5:
            break
        if c["columns"][0] in used_cols or c["columns"][1] in used_cols:
            continue
        c1, c2 = (by_name[x] for x in c["columns"])
        skew = max(abs(float(c1.get("skew") or 0)), abs(float(c2.get("skew") or 0)))
        test = "spearman" if skew > 1.25 else "pearson"
        selected.append(
            {
                "kind": "correlation",
                "test": test,
                "test_requested": "",
                "test_changed": False,
                "columns": c["columns"],
                "group": "",
                "question": f"Are {c['columns'][0]} and {c['columns'][1]} related?",
                "rationale": "Rule-based choice: two numeric measures with enough non-missing values."
                + (" A rank correlation was preferred because of skew." if test == "spearman" else ""),
                "origin": "fallback",
            }
        )
        used_cols.update(c["columns"])
        if len([s for s in selected if s["kind"] == "correlation"]) >= 2:
            break
    return selected[:MAX_ANALYSES]


def _dedupe_valid(
    raw_analyses: list[Any],
    profile: dict[str, Any],
    roles: dict[str, dict[str, str]],
    by_cf: dict[str, str],
    *,
    default_origin: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    valid: list[dict[str, Any]] = []
    notes: list[str] = []
    seen: set[tuple[Any, ...]] = set()
    seen_groups: set[str] = set()
    for raw in raw_analyses:
        if not isinstance(raw, dict):
            notes.append("Ignored a malformed analysis suggestion.")
            continue
        item, rejection = _validate_one(raw, profile, roles, by_cf, default_origin=default_origin)
        if rejection:
            notes.append(rejection)
            continue
        assert item is not None
        key = _analysis_key(item)
        if key in seen:
            notes.append("Removed a duplicate analysis suggestion.")
            continue
        if item["kind"] == "group":
            if item["group"] in seen_groups:
                notes.append("Kept only one comparison per grouping column.")
                continue
            seen_groups.add(item["group"])
        seen.add(key)
        valid.append(item)
        if len(valid) >= MAX_ANALYSES:
            break
    return valid, notes


def _analyses_from_slots(
    raw: dict[str, Any], profile: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Translate the fixed-slot planner response into raw analysis proposals."""
    candidates = {
        str(c["id"]).upper(): c for c in profile.get("candidate_analyses", [])
    }
    by_id = {str(c["id"]): c for c in profile.get("candidate_analyses", [])}
    notes: list[str] = []
    out: list[dict[str, Any]] = []

    def pick(slot: Any, expected_kind: str, label: str) -> dict[str, Any] | None:
        if not isinstance(slot, dict):
            return None
        cid = str(slot.get("candidate_id") or "").strip().upper()
        if not cid:
            return None
        cand = candidates.get(cid) or by_id.get(cid)
        if cand is None:
            notes.append(f"{label}: candidate {cid} is not in the supplied menu.")
            return None
        if cand["kind"] != expected_kind:
            notes.append(f"{label}: candidate {cid} is a {cand['kind']} candidate, not {expected_kind}.")
            return None
        return cand

    def group_analysis(slot: Any, label: str) -> dict[str, Any] | None:
        cand = pick(slot, "group", label)
        if cand is None:
            return None
        slot_test = _normalize_test(slot.get("test")) if isinstance(slot, dict) else None
        options = list(cand.get("test_options") or [])
        test = slot_test or (options[0] if options else "welch_t")
        return {
            "kind": "group",
            "test": test,
            "columns": list(cand["columns"]),
            "group": str(cand.get("group") or ""),
            "question": "",
            "rationale": _clean_text(slot.get("rationale") if isinstance(slot, dict) else "", "", 350),
            "origin": "ai",
        }

    primary = group_analysis(raw.get("primary_group"), "primary_group")
    if primary is not None:
        out.append(primary)
    secondary = group_analysis(raw.get("secondary_group"), "secondary_group")
    if secondary is not None:
        if primary is not None and secondary["group"] == primary["group"]:
            notes.append("secondary_group repeated the primary grouping column; it was skipped.")
        else:
            out.append(secondary)

    assoc_slot = raw.get("association")
    assoc = pick(assoc_slot, "association", "association")
    if assoc is not None:
        out.append(
            {
                "kind": "association",
                "test": "chi_square",
                "columns": list(assoc["columns"]),
                "group": "",
                "question": "",
                "rationale": _clean_text(
                    assoc_slot.get("rationale") if isinstance(assoc_slot, dict) else "", "", 350
                ),
                "origin": "ai",
            }
        )

    corr_slots = raw.get("correlations")
    if isinstance(corr_slots, list):
        for index, slot in enumerate(corr_slots[:2]):
            corr = pick(slot, "correlation", f"correlations[{index}]")
            if corr is None:
                continue
            slot_test = _normalize_test(slot.get("test")) if isinstance(slot, dict) else None
            test = slot_test if slot_test in {"pearson", "spearman"} else (
                (list(corr.get("test_options") or []) or ["pearson"])[0]
            )
            out.append(
                {
                    "kind": "correlation",
                    "test": test,
                    "columns": list(corr["columns"]),
                    "group": "",
                    "question": "",
                    "rationale": _clean_text(
                        slot.get("rationale") if isinstance(slot, dict) else "", "", 350
                    ),
                    "origin": "ai",
                }
            )
    return out, notes


def _fill_missing_slots(
    valid: list[dict[str, Any]],
    profile: dict[str, Any],
    roles: dict[str, dict[str, str]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Fill any unfilled slot with structurally chosen rule-based analyses.

    Only used for the fixed-slot planner format. The added analyses are clearly
    marked as fallback and the report discloses them.
    """
    candidates = profile.get("candidate_analyses", [])
    fallback_all = _fallback_analyses(profile, roles)
    fallback_groups = [a for a in fallback_all if a["kind"] == "group"]
    additions: list[dict[str, Any]] = []

    def total_groups() -> list[dict[str, Any]]:
        return [a for a in valid + additions if a["kind"] == "group"]

    def total_assoc() -> list[dict[str, Any]]:
        return [a for a in valid + additions if a["kind"] == "association"]

    def total_corrs() -> list[dict[str, Any]]:
        return [a for a in valid + additions if a["kind"] == "correlation"]

    group_cols = {str(c.get("group")) for c in candidates if c["kind"] == "group"}
    target_groups = min(2, len(group_cols))
    existing_group_cols = {a["group"] for a in valid if a["kind"] == "group"}
    for fg in fallback_groups:
        if len(total_groups()) >= target_groups or len(valid) + len(additions) >= MAX_ANALYSES:
            break
        if fg["group"] in existing_group_cols:
            continue
        additions.append(
            {
                **fg,
                "origin": "fallback",
                "rationale": (
                    "Rule-based completion for the second distinct grouping factor."
                    if existing_group_cols
                    else fg["rationale"]
                ),
            }
        )
        existing_group_cols.add(fg["group"])

    assoc_candidates = [c for c in candidates if c["kind"] == "association"]
    if assoc_candidates and not total_assoc() and len(valid) + len(additions) < MAX_ANALYSES:
        fa = next((a for a in fallback_all if a["kind"] == "association"), None)
        if fa is not None:
            additions.append(
                {**fa, "origin": "fallback", "rationale": "Rule-based completion for the association slot."}
            )

    corr_candidates = [c for c in candidates if c["kind"] == "correlation"]
    target_corrs = min(2, len(corr_candidates))
    used_keys = {_analysis_key(a) for a in valid + additions}
    for fa in [a for a in fallback_all if a["kind"] == "correlation"]:
        if len(total_corrs()) >= target_corrs or len(valid) + len(additions) >= MAX_ANALYSES:
            break
        key = _analysis_key(fa)
        if key in used_keys:
            continue
        additions.append(
            {**fa, "origin": "fallback", "rationale": "Rule-based completion for a correlation slot."}
        )
        used_keys.add(key)

    notes: list[str] = []
    if additions:
        notes.append(
            f"Completed {len(additions)} unfilled analysis slot{'s' if len(additions) != 1 else ''} with the transparent rule-based fallback."
        )
    return valid + additions, notes


def normalize_plan(
    raw: dict[str, Any],
    profile: dict[str, Any],
    *,
    source: str = "ollama",
) -> dict[str, Any]:
    """Validate a raw planner response and enrich it into the plan used by the engine."""
    by_cf = {c["name"].casefold(): c["name"] for c in profile["columns"]}
    default_roles = _default_roles(profile)
    roles: dict[str, dict[str, str]] = {}
    for c in profile["columns"]:
        name = c["name"]
        roles[name] = dict(default_roles[name])
        roles[name]["source"] = "rule"

    raw_roles = raw.get("column_roles")
    if isinstance(raw_roles, list):
        for item in raw_roles:
            if not isinstance(item, dict):
                continue
            col = _canonical_column(item.get("column"), by_cf)
            if col is None:
                continue
            role_text = str(item.get("role") or "").strip().lower()
            role_alias = {
                "target": "outcome",
                "treatment": "group",
                "grouping": "group",
                "factor": "group",
                "feature": "covariate",
                "numeric": "covariate",
                "id": "identifier",
                "date": "datetime",
                "drop": "ignore",
                "exclude": "ignore",
                "text": "ignore",
            }
            role_text = role_alias.get(role_text, role_text)
            if role_text not in ALLOWED_ROLES:
                continue
            entry = next(c for c in profile["columns"] if c["name"] == col)
            role_clean = _sanitize_role(entry, role_text)
            reason = _clean_text(item.get("reason"), "", 200)
            if not reason:
                reason = default_roles[col]["reason"]
            roles[col] = {"role": role_clean, "reason": reason, "source": "ai"}

    cleaning_raw = raw.get("cleaning") if isinstance(raw.get("cleaning"), dict) else {}
    cleaning = {
        "drop_footer_rows": bool(cleaning_raw.get("drop_footer_rows"))
        and int(profile.get("suspected_footer_rows", 0)) > 0,
        "drop_sparse_columns": bool(cleaning_raw.get("drop_sparse_columns")),
    }
    if not cleaning_raw and source == "rules":
        # Transparent rules fallback: remove trailing summary rows when they were
        # detected and drop columns that are mostly empty.
        cleaning["drop_footer_rows"] = int(profile.get("suspected_footer_rows", 0)) > 0
        cleaning["drop_sparse_columns"] = any(
            c.get("sparse") or float(c.get("missing_pct") or 0) >= 50
            for c in profile["columns"]
        )
    focus = _clean_text(
        raw.get("focus"),
        "Profile the dataset and test its most interpretable group differences, associations, and relationships.",
        500,
    )
    planner_note = _clean_text(raw.get("planner_note"), "", 400)

    use_slots = any(
        key in raw for key in ("primary_group", "secondary_group", "association", "correlations")
    )
    slot_notes: list[str] = []
    if use_slots:
        raw_analyses, slot_notes = _analyses_from_slots(raw, profile)
    else:
        raw_analyses = raw.get("analyses") if isinstance(raw.get("analyses"), list) else []
    valid, notes = _dedupe_valid(raw_analyses, profile, roles, by_cf, default_origin="ai")
    notes = slot_notes + notes
    supplemented = False
    if not valid:
        fallback = _fallback_analyses(profile, roles)
        if fallback:
            valid = fallback
            supplemented = True
            if raw_analyses:
                notes.append("No valid model-proposed analysis remained; a rule-based set was used instead.")
    elif use_slots:
        valid, fill_notes = _fill_missing_slots(valid, profile, roles)
        if fill_notes:
            notes.extend(fill_notes)
            supplemented = True
    if supplemented and source == "ollama":
        source = "ollama+fallback"
    return {
        "focus": focus,
        "planner_note": planner_note,
        "column_roles": [
            {"column": c["name"], "role": roles[c["name"]]["role"], "reason": roles[c["name"]]["reason"]}
            for c in profile["columns"]
        ],
        "roles": roles,
        "cleaning": cleaning,
        "analyses": valid[:MAX_ANALYSES],
        "source": source,
        "supplemented": supplemented,
        "validation_notes": notes[:10],
    }


def plan_analysis(profile: dict[str, Any]) -> dict[str, Any]:
    """Ask the local model for a plan, falling back transparently if needed."""
    started = time.perf_counter()
    status = ollama_status()
    model = status.get("model") if status.get("ready") else None
    base_info: dict[str, Any] = {
        "model": model,
        "ollama_reachable": bool(status.get("reachable")),
        "ready": bool(status.get("ready")),
        "available_models": status.get("available_models", []),
    }
    if status.get("ready") and model:
        try:
            raw = _ask_planner(model, profile)
            plan = normalize_plan(raw, profile, source="ollama")
            plan.update(base_info)
            plan["latency_ms"] = int(round((time.perf_counter() - started) * 1000))
            plan["error"] = None
            return plan
        except Exception as exc:  # planner failures must never take down reporting
            error = str(exc)[:400]
    else:
        error = str(status.get("error") or "No local planner is ready.")

    plan = normalize_plan({}, profile, source="rules")
    plan.update(base_info)
    plan["source"] = "rules"
    plan["supplemented"] = False
    plan["latency_ms"] = int(round((time.perf_counter() - started) * 1000))
    plan["error"] = error
    return plan


def revalidate_plan(plan: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Re-check a plan after optional cleaning removed rows or columns."""
    by_cf = {c["name"].casefold(): c["name"] for c in profile["columns"]}
    old_roles = plan.get("roles", {}) if isinstance(plan.get("roles"), dict) else {}
    default_roles = _default_roles(profile)
    roles: dict[str, dict[str, str]] = {}
    for c in profile["columns"]:
        name = c["name"]
        old = old_roles.get(name)
        if isinstance(old, dict) and old.get("role") in ALLOWED_ROLES:
            roles[name] = {
                "role": _sanitize_role(c, str(old["role"])),
                "reason": _clean_text(old.get("reason"), default_roles[name]["reason"], 200),
                "source": str(old.get("source") or "ai"),
            }
        else:
            roles[name] = dict(default_roles[name])
    valid, notes = _dedupe_valid(
        list(plan.get("analyses") or []),
        profile,
        roles,
        by_cf,
        default_origin=str(plan.get("source") or "ai").split("+")[0],
    )
    supplemented = bool(plan.get("supplemented"))
    source = str(plan.get("source") or "ollama")
    if not valid:
        fallback = _fallback_analyses(profile, roles)
        if fallback:
            valid = fallback
            if plan.get("analyses"):
                notes.append("Cleaning removed the planned test columns; rule-based analyses were substituted.")
            supplemented = True
            if source == "ollama":
                source = "ollama+fallback"
    merged_notes = list(plan.get("validation_notes") or [])
    for note in notes:
        if note not in merged_notes:
            merged_notes.append(note)
    out = dict(plan)
    out.update(
        {
            "roles": roles,
            "column_roles": [
                {"column": c["name"], "role": roles[c["name"]]["role"], "reason": roles[c["name"]]["reason"]}
                for c in profile["columns"]
            ],
            "analyses": valid[:MAX_ANALYSES],
            "source": source,
            "supplemented": supplemented,
            "validation_notes": merged_notes[:10],
        }
    )
    return out


def fallback_roles_for_report(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Return serialisable roles with source metadata."""
    return [
        {
            "column": col,
            "role": info["role"],
            "reason": info["reason"],
            "source": info.get("source", "ai"),
        }
        for col, info in plan.get("roles", {}).items()
    ]
