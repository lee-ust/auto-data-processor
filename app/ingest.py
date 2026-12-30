"""Reading, cleaning, and profiling tabular data.

Only conventional rectangular tables are targeted: a header row followed by
observations. The cleaning rules below are deliberately conservative so the
same data-cleaning decisions are made for every report.
"""

from __future__ import annotations

import csv
import codecs
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import ALLOWED_EXTENSIONS, MAX_ROWS, MAX_UPLOAD_BYTES, MAX_UPLOAD_MB, SPARSE_THRESHOLD


class DataError(ValueError):
    """A user-facing problem with an uploaded dataset."""


@dataclass
class LoadedTable:
    df: pd.DataFrame
    meta: dict[str, Any]
    warnings: list[str] = field(default_factory=list)


_FOOTER_RE = re.compile(
    r"^(grand\s+total|total|totals|subtotal|sum|summary|average|avg|mean|overall|all)$"
    r"|^(grand\s+total|subtotal|total|summary)\b",
    re.IGNORECASE,
)
_DATE_LIKE_RE = re.compile(
    r"^(\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
    r"|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})$"
)
_CODE_ID_RE = re.compile(r"^[A-Za-z]{1,5}[-_]?\d{2,}$")
_ID_NAME_RE = re.compile(r"(^|[_\s-])(id|uuid|guid|index)([_\s-]|$)", re.IGNORECASE)
_DATE_NAME_RE = re.compile(r"(date|time|timestamp|dob|created|updated|month|year)", re.IGNORECASE)


def _is_bool_dtype(dtype: Any) -> bool:
    return pd.api.types.is_bool_dtype(dtype)


def _is_datetime_dtype(dtype: Any) -> bool:
    return pd.api.types.is_datetime64_any_dtype(dtype)


def _is_numeric_dtype(dtype: Any) -> bool:
    return pd.api.types.is_numeric_dtype(dtype) and not _is_bool_dtype(dtype)


def _string_like_columns(df: pd.DataFrame) -> list[str]:
    return [
        str(c)
        for c in df.columns
        if not _is_numeric_dtype(df[c].dtype)
        and not _is_datetime_dtype(df[c].dtype)
        and not _is_bool_dtype(df[c].dtype)
    ]


def _sanitize_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    names: list[str] = []
    used: set[str] = set()
    for i, raw in enumerate(df.columns):
        name = "" if raw is None else str(raw)
        name = name.replace("\ufeff", "").strip()
        name = re.sub(r"\s+", " ", name)
        if not name or name.lower().startswith("unnamed:"):
            name = f"Column {i + 1}"
        # Remove characters that render poorly in charts/PDFs.
        name = name.replace("\n", " ").replace("\r", " ").replace("\t", " ").strip()
        base = name or f"Column {i + 1}"
        candidate, n = base, 2
        while candidate.casefold() in used:
            candidate = f"{base} ({n})"
            n += 1
        used.add(candidate.casefold())
        names.append(candidate)
    df.columns = names
    return df


def _detect_delimiter(text: str, extension: str) -> str:
    if extension == ".tsv":
        return "\t"
    sample = "\n".join(text.splitlines()[:30])
    if not sample.strip():
        return ","
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        # Choose the candidate that yields the most consistent field count.
        best, best_score = ",", -1.0
        lines = [ln for ln in sample.splitlines() if ln.strip()][:15]
        for delim in [",", ";", "\t", "|"]:
            counts = [len(next(csv.reader([ln], delimiter=delim))) for ln in lines]
            if not counts or max(counts) <= 1:
                continue
            mode = max(set(counts), key=counts.count)
            score = counts.count(mode) / len(counts) + (mode - 1) * 0.01
            if score > best_score:
                best, best_score = delim, score
        return best


def _sniff_text_encoding(path: Path) -> tuple[str, str]:
    """Detect a text encoding from the first 2 MB and return a decoded sample.

    An incremental decoder tolerates a multibyte character cut off at the end
    of the sample, so a UTF-8 file is never mistaken for cp1252/latin-1.
    """
    with path.open("rb") as handle:
        sample = handle.read(2 * 1024 * 1024)
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoder = codecs.getincrementaldecoder(encoding)(errors="strict")
            return encoding, decoder.decode(sample, final=False)
        except (UnicodeDecodeError, LookupError):
            continue
    return "latin-1", sample.decode("latin-1", errors="replace")


def read_table(path: Path, filename: str, sheet: str | None = None) -> LoadedTable:
    """Load a CSV/TSV/XLSX/XLS file into a DataFrame without altering values yet."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DataError(
            "Unsupported file type. Upload a .csv, .tsv, .xlsx, or .xls file."
        )
    size = path.stat().st_size
    if size <= 0:
        raise DataError("The uploaded file is empty.")
    if size > MAX_UPLOAD_BYTES:
        raise DataError(f"The file is larger than the {MAX_UPLOAD_MB} MB upload limit.")

    warnings: list[str] = []
    meta: dict[str, Any] = {
        "file_type": ext.lstrip("."),
        "size_bytes": int(size),
        "sheet": None,
        "sheets": [],
        "encoding": None,
        "delimiter": None,
        "truncated": False,
    }

    if ext in {".csv", ".tsv"}:
        encoding_used, sample_text = _sniff_text_encoding(path)
        delimiter = _detect_delimiter(sample_text, ext)
        meta["encoding"] = encoding_used
        meta["delimiter"] = delimiter
        try:
            df = pd.read_csv(
                path,
                sep=delimiter,
                engine="c",
                on_bad_lines="skip",
                skip_blank_lines=True,
                low_memory=False,
                encoding=encoding_used,
            )
        except Exception as exc:  # pragma: no cover - pandas error wording varies
            # The C parser is much faster for large files; fall back to the
            # Python parser for unusual quoting/dialect combinations it rejects.
            try:
                df = pd.read_csv(
                    path,
                    sep=delimiter,
                    engine="python",
                    on_bad_lines="skip",
                    skip_blank_lines=True,
                    encoding=encoding_used,
                )
            except Exception:
                raise DataError(f"Could not parse this text table: {exc}") from exc
        if delimiter not in {",", "\t"}:
            warnings.append(f"Detected a '{delimiter}' delimiter in the text file.")
    else:
        try:
            workbook = pd.ExcelFile(path)
        except Exception as exc:
            if ext == ".xls":
                raise DataError(
                    "Could not read this .xls workbook. Re-save it as .xlsx and try again."
                ) from exc
            raise DataError(f"Could not open this Excel workbook: {exc}") from exc
        sheets = [str(s) for s in workbook.sheet_names]
        if not sheets:
            raise DataError("The workbook contains no worksheets.")
        chosen = sheet if sheet in sheets else sheets[0]
        if sheet and sheet not in sheets:
            warnings.append(
                f'Sheet "{sheet}" was not found; the first sheet "{chosen}" was used instead.'
            )
        meta["sheet"] = chosen
        meta["sheets"] = sheets
        try:
            df = workbook.parse(chosen)
        except Exception as exc:
            raise DataError(f"Could not read worksheet \"{chosen}\": {exc}") from exc
        finally:
            workbook.close()
        if len(sheets) > 1:
            warnings.append(
                f'Only the "{chosen}" sheet was analysed ({len(sheets)} sheets in workbook).'
            )

    if len(df.columns) == 0:
        raise DataError("No columns were found. Check that the file has a header row.")
    df = _sanitize_headers(df)
    if len(df) == 0:
        raise DataError("The file has a header row but no data rows to analyse.")
    # Remove completely empty trailing columns early.
    df = df.dropna(axis=1, how="all")
    if len(df.columns) == 0:
        raise DataError("No data columns were found after removing empty columns.")
    meta["raw_rows"] = int(len(df))
    meta["raw_columns"] = int(len(df.columns))
    if len(df) > MAX_ROWS:
        df = df.head(MAX_ROWS).copy()
        meta["truncated"] = True
        warnings.append(
            f"The table has more than {MAX_ROWS:,} rows; the first {MAX_ROWS:,} were analysed."
        )
    return LoadedTable(df=df, meta=meta, warnings=warnings)


def _add_action(
    actions: list[dict[str, Any]],
    kind: str,
    label: str,
    count: int,
    detail: str,
    **extra: Any,
) -> None:
    if count <= 0:
        return
    actions.append(
        {"type": kind, "label": label, "count": int(count), "detail": detail, **extra}
    )


def _trim_cells(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in _string_like_columns(df):
        s = df[col].astype("string").str.strip()
        df[col] = s.mask(s == "", pd.NA)
    return df


def _repeated_header_mask(df: pd.DataFrame) -> pd.Series:
    matches = pd.Series(0, index=df.index, dtype="int32")
    for col in df.columns:
        if _is_numeric_dtype(df[col].dtype) or _is_datetime_dtype(df[col].dtype):
            continue
        matches += (
            df[col].astype("string").str.strip().str.casefold()
            == str(col).strip().casefold()
        ).fillna(False).astype("int32")
    needed = max(2, math.ceil(0.6 * len(df.columns)))
    return matches >= needed


def basic_clean(df: pd.DataFrame, actions: list[dict[str, Any]]) -> pd.DataFrame:
    """Apply safe, deterministic cleaning shared by every report."""
    df = df.copy()
    rows_start = len(df)
    cols_start = len(df.columns)

    # Strings are trimmed before every other check so " Male " and "Male" agree.
    df = _trim_cells(df)

    empty_cols = [str(c) for c in df.columns if df[c].isna().all()]
    if empty_cols:
        df = df.drop(columns=empty_cols)
        _add_action(
            actions,
            "empty_columns",
            "Empty columns removed",
            len(empty_cols),
            ", ".join(empty_cols[:6]),
        )

    header_mask = _repeated_header_mask(df)
    if bool(header_mask.any()):
        n = int(header_mask.sum())
        df = df.loc[~header_mask]
        _add_action(
            actions,
            "repeated_headers",
            "Repeated header rows removed",
            n,
            "Rows that duplicated the column headings inside the data.",
        )

    before = len(df)
    df = df.dropna(axis=0, how="all")
    _add_action(
        actions,
        "empty_rows",
        "Empty rows removed",
        before - len(df),
        "Rows with no values in any column.",
    )

    before = len(df)
    df = df.loc[~df.duplicated(keep="first")]
    _add_action(
        actions,
        "duplicate_rows",
        "Duplicate rows removed",
        before - len(df),
        "Exact copies of an earlier row (first occurrence kept).",
    )

    return df.reset_index(drop=True)


def _try_numeric(series: pd.Series) -> pd.Series | None:
    """Return a numeric version of a text column when >=90% of values parse."""
    s = series.astype("string").str.strip()
    nonnull = s.dropna()
    if len(nonnull) == 0:
        return None
    # Preserve zero-padded codes such as ZIP codes or study IDs as categories.
    leading_zero = nonnull.str.match(r"^[+-]?0\d+").mean()
    if leading_zero > 0.2:
        return None
    cleaned = (
        nonnull.str.replace(",", "", regex=False)
        .str.replace("−", "-", regex=False)
        .str.replace("–", "-", regex=False)
    )
    parsed = pd.to_numeric(cleaned, errors="coerce")
    if parsed.notna().mean() < 0.9:
        return None
    full = (
        s.str.replace(",", "", regex=False)
        .str.replace("−", "-", regex=False)
        .str.replace("–", "-", regex=False)
    )
    return pd.to_numeric(full, errors="coerce")


def coerce_numeric_columns(
    df: pd.DataFrame, actions: list[dict[str, Any]]
) -> pd.DataFrame:
    df = df.copy()
    converted: list[str] = []
    for col in _string_like_columns(df):
        if df[col].isna().all():
            continue
        parsed = _try_numeric(df[col])
        if parsed is not None:
            df[col] = parsed
            converted.append(col)
    _add_action(
        actions,
        "numeric_text",
        "Numeric text converted",
        len(converted),
        "Columns stored as text but containing numbers (e.g., \"1,240\").",
        columns=converted,
    )
    return df


def _looks_like_dates(series: pd.Series) -> bool:
    s = series.dropna().astype("string").str.strip()
    if len(s) == 0:
        return False
    sample = s.head(80)
    if sample.str.match(_DATE_LIKE_RE).mean() < 0.8:
        return False
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return bool(parsed.notna().mean() >= 0.9)


def infer_kind(series: pd.Series, column_name: str = "") -> str:
    """Classify a column as numeric, categorical, datetime, or text."""
    if _is_bool_dtype(series.dtype):
        return "categorical"
    if _is_numeric_dtype(series.dtype):
        return "numeric"
    if _is_datetime_dtype(series.dtype):
        return "datetime"
    nonnull = series.dropna()
    if len(nonnull) == 0:
        return "categorical"
    s = nonnull.astype("string").str.strip()
    if _looks_like_dates(s):
        return "datetime"
    unique = int(s.nunique())
    ratio = unique / max(len(s), 1)
    avg_len = float(s.str.len().mean())
    if unique >= 25 and ratio >= 0.85 and avg_len >= 12:
        return "text"
    if _CODE_ID_RE.match(str(s.iloc[0])) and s.str.match(_CODE_ID_RE).mean() >= 0.9:
        return "categorical"
    return "categorical"


def _is_identifier(series: pd.Series, name: str, kind: str) -> bool:
    lower = name.strip().lower()
    nonnull = series.dropna()
    if len(nonnull) < 5:
        return False
    unique = int(nonnull.nunique())
    ratio = unique / len(nonnull)
    if re.search(r"(^|[_\s-])(id|uuid|guid|index)([_\s-]|$)", lower) or lower.endswith("_id"):
        return True
    if lower in {"patient", "subject", "sample", "record"} and ratio > 0.8:
        return True
    if any(tok in lower for tok in ("patient", "subject", "sample", "record", "row")) and lower.endswith("id"):
        return True
    if kind == "numeric":
        s = pd.to_numeric(nonnull, errors="coerce").dropna()
        if len(s) >= 20 and ratio >= 0.99:
            integral = np.allclose(s.to_numpy(dtype=float), np.round(s.to_numpy(dtype=float)))
            if integral:
                sorted_s = np.sort(s.to_numpy(dtype=float))
                diffs = np.diff(sorted_s)
                if len(diffs) and np.mean(diffs == 1) >= 0.95:
                    return True
    if kind == "categorical":
        s = nonnull.astype("string").str.strip()
        if len(s) >= 10 and unique / len(s) >= 0.95 and s.str.match(_CODE_ID_RE).mean() >= 0.9:
            return True
    return False


def _round(value: Any, digits: int = 4) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return round(f, digits)


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (bool, np.bool_)):
        return "True" if bool(value) else "False"
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (float, np.floating)):
        if not math.isfinite(float(value)):
            return ""
        if float(value).is_integer():
            return str(int(value))
        return f"{float(value):.6g}"
    return str(value)


def describe_column(series: pd.Series, kind: str) -> dict[str, Any]:
    """Compute a compact description used by the planner and report."""
    n = int(len(series))
    nonnull = series.dropna()
    missing = int(n - len(nonnull))
    unique = int(nonnull.nunique())
    out: dict[str, Any] = {
        "missing": missing,
        "missing_pct": round(100 * missing / n, 2) if n else 0.0,
        "unique": unique,
        "constant": unique <= 1,
        "samples": [],
    }
    if kind == "numeric":
        s = pd.to_numeric(nonnull, errors="coerce").dropna()
        if len(s):
            out.update(
                {
                    "min": _round(s.min()),
                    "q1": _round(s.quantile(0.25)),
                    "median": _round(s.median()),
                    "mean": _round(s.mean()),
                    "q3": _round(s.quantile(0.75)),
                    "max": _round(s.max()),
                    "std": _round(s.std(ddof=1)) if len(s) > 1 else None,
                    "skew": _round(s.skew()) if len(s) > 2 else None,
                }
            )
            out["samples"] = [_to_text(v) for v in pd.unique(s)[:4]]
            is_integral = bool(np.allclose(s.to_numpy(dtype=float), np.round(s.to_numpy(dtype=float))))
            out["numeric_type"] = "integer" if is_integral else "float"
            if unique <= 10:
                counts = s.value_counts().sort_index()
                out["levels"] = [
                    {
                        "value": _to_text(value),
                        "count": int(count),
                        "pct": round(100 * int(count) / max(len(s), 1), 1),
                    }
                    for value, count in counts.items()
                ]
        out["inferred_type"] = "numeric"
    elif kind == "datetime":
        parsed = pd.to_datetime(nonnull, errors="coerce", format="mixed")
        valid = parsed.dropna()
        if len(valid):
            out["min"] = valid.min().strftime("%Y-%m-%d")
            out["max"] = valid.max().strftime("%Y-%m-%d")
        out["samples"] = [_to_text(v) for v in nonnull.head(4)]
        out["inferred_type"] = "date/time"
    else:
        s = nonnull.astype("string").str.strip()
        counts = s.value_counts(dropna=True)
        out["levels"] = []
        for value, count in counts.head(10).items():
            out["levels"].append(
                {
                    "value": _to_text(value),
                    "count": int(count),
                    "pct": round(100 * int(count) / max(len(s), 1), 1),
                }
            )
        out["samples"] = [_to_text(v) for v in counts.index[:4]]
        if len(counts):
            out["mode"] = _to_text(counts.index[0])
            out["mode_pct"] = round(100 * int(counts.iloc[0]) / max(len(s), 1), 1)
        out["inferred_type"] = "text" if kind == "text" else "category"
    return out


def profile_dataframe(df: pd.DataFrame, include_candidates: bool = True) -> dict[str, Any]:
    """Return a prompt-safe data profile and statistical metadata."""
    n = int(len(df))
    columns_out: list[dict[str, Any]] = []
    kinds: dict[str, str] = {}
    for col in df.columns:
        name = str(col)
        series = df[col]
        kind = infer_kind(series, name)
        kinds[name] = kind
        desc = describe_column(series, kind)
        identifier = _is_identifier(series, name, kind)
        entry: dict[str, Any] = {
            "name": name,
            "kind": kind,
            "identifier_suspect": bool(identifier),
            "sparse": bool(desc["missing_pct"] >= SPARSE_THRESHOLD * 100),
            **desc,
        }
        # Keep date/time and text columns compact in the prompt.
        entry.pop("levels", None) if kind in {"datetime", "text"} else None
        columns_out.append(entry)

    profile: dict[str, Any] = {
        "shape": {"rows": n, "columns": int(len(df.columns))},
        "columns": columns_out,
        "kinds": kinds,
    }
    if include_candidates:
        profile["candidate_analyses"] = build_candidates(columns_out, kinds, n)
        footer_rows, examples = detect_footer_rows(df)
        profile["suspected_footer_rows"] = int(len(footer_rows))
        profile["footer_row_examples"] = examples
    return profile


def is_group_eligible(entry: dict[str, Any]) -> bool:
    kind = entry["kind"]
    if entry.get("identifier_suspect") or entry.get("constant"):
        return False
    if kind == "categorical":
        return 2 <= int(entry["unique"]) <= 8
    if kind == "numeric":
        return 2 <= int(entry["unique"]) <= 6
    return False


_DEMO_TOKENS = {
    "age", "ages", "sex", "gender", "race", "ethnicity", "income", "education",
    "region", "site", "year", "years", "month", "months", "week", "weeks",
    "day", "days", "time", "duration", "visit", "visits", "id",
}
_PRIMARY_OUTCOME_PARTS = (
    "systolic", "diastolic", "blood_pressure", "blood pressure", "heart_rate",
    "heart rate", "spo2", "pulse", "temperature",
)
_SECONDARY_OUTCOME_PARTS = (
    "bmi", "weight", "cholesterol", "glucose", "hba1c", "score", "pain",
    "symptom", "function", "outcome", "response", "recovery", "survival",
    "mortality", "petal", "sepal", "length", "width", "volume", "diameter",
    "concentration", "count", "rate", "level",
)
_EVENT_PARTS = (
    "event", "outcome", "status", "result", "response", "adverse", "diagnosis",
    "disease", "risk", "complication", "symptom",
)
_EXPOSURE_PARTS = (
    "treatment", "arm", "drug", "exposure", "intervention", "therapy", "group",
    "cohort", "condition", "smoking", "exercise", "diet",
)


def _name_tokens(name: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", name.lower()) if t}


def _is_demographic_name(name: str) -> bool:
    lower = name.lower()
    return bool(_name_tokens(name) & _DEMO_TOKENS) or lower.startswith(("follow_up", "followup"))


def _outcome_priority(entry: dict[str, Any], index: int) -> tuple[int, int, int, int]:
    """Prefer clinical measurements over demographics when curating the menu."""
    lower = entry["name"].lower()
    tokens = _name_tokens(entry["name"])
    demo = _is_demographic_name(entry["name"])
    if any(part in lower for part in _PRIMARY_OUTCOME_PARTS) or "bp" in tokens:
        measurement = 0
    elif any(part in lower for part in _SECONDARY_OUTCOME_PARTS):
        measurement = 1
    else:
        measurement = 2
    continuous = 0 if entry.get("numeric_type") == "float" else 1
    return (1 if demo else 0, measurement, continuous, index)


def build_candidates(
    columns: list[dict[str, Any]], kinds: dict[str, str], n: int
) -> list[dict[str, Any]]:
    """Create a menu of sensible, non-identifier analyses for the planner."""
    by_name = {c["name"]: c for c in columns}
    group_cols = [c for c in columns if is_group_eligible(c) and c["missing_pct"] < 50]
    num_cols = [
        c
        for c in columns
        if c["kind"] == "numeric"
        and not c.get("identifier_suspect")
        and not c["constant"]
        and c["missing_pct"] < 50
        and c.get("min") is not None
    ]
    outcomes = [c for c in num_cols if c.get("unique", 0) >= 3]
    # Curate the menu so the model sees measurements before demographics and
    # every grouping factor gets represented instead of one factor filling it.
    outcomes.sort(key=lambda c: _outcome_priority(c, num_cols.index(c)))
    candidates: list[dict[str, Any]] = []

    gid = 0
    for g in group_cols:
        levels = g.get("levels") or []
        level_count = int(g.get("unique", 0))
        added_for_group = 0
        for y in outcomes:
            if g["name"] == y["name"]:
                continue
            if len(levels) and level_count <= 8:
                # Categorical levels include counts; numeric group levels are
                # checked from the data only in the validation pass.
                min_count = min((lv.get("count", 0) for lv in levels), default=n)
                if min_count < 3:
                    continue
            if gid >= 30 or added_for_group >= 4:
                break
            gid += 1
            added_for_group += 1
            candidates.append(
                {
                    "id": f"G{gid}",
                    "kind": "group",
                    "outcome": y["name"],
                    "group": g["name"],
                    "columns": [y["name"]],
                    "group_levels": level_count,
                    "test_options": (
                        ["welch_t", "mann_whitney", "student_t"]
                        if level_count == 2
                        else ["anova", "kruskal_wallis"]
                    ),
                    "note": (
                        f"Numeric outcome '{y['name']}' compared across the "
                        f"{level_count} levels of '{g['name']}'."
                    ),
                }
            )

    cats = [
        c
        for c in columns
        if c["kind"] == "categorical"
        and not c.get("identifier_suspect")
        and not c["constant"]
        and 2 <= int(c["unique"]) <= 8
        and c["missing_pct"] < 50
    ]
    cat_pairs: list[tuple[int, int, dict[str, Any], dict[str, Any]]] = []
    for i, c1 in enumerate(cats):
        for j in range(i + 1, len(cats)):
            c2 = cats[j]
            names = [c1["name"].lower(), c2["name"].lower()]
            has_event = any(any(p in nm for p in _EVENT_PARTS) for nm in names)
            has_exposure = any(any(p in nm for p in _EXPOSURE_PARTS) for nm in names)
            cat_pairs.append(
                (
                    0 if has_event else 1,
                    0 if (has_event and has_exposure) else (1 if has_exposure else 2),
                    c1,
                    c2,
                )
            )
    cat_pairs.sort(key=lambda t: (t[0], t[1], columns.index(t[2]), columns.index(t[3])))
    for aid, (_, _, c1, c2) in enumerate(cat_pairs[:8], start=1):
        candidates.append(
            {
                "id": f"A{aid}",
                "kind": "association",
                "columns": [c1["name"], c2["name"]],
                "group": "",
                "test_options": ["chi_square"],
                "note": f"Association between categorical variables '{c1['name']}' and '{c2['name']}'.",
            }
        )

    pair_scores: list[tuple[int, int, int, int, dict[str, Any], dict[str, Any]]] = []
    for i, n1 in enumerate(num_cols):
        for j in range(i + 1, len(num_cols)):
            n2 = num_cols[j]
            p1 = _outcome_priority(n1, i)
            p2 = _outcome_priority(n2, j)
            demo = 1 if p1[0] or p2[0] else 0
            relevance = 0 if (p1[1] <= 1 and p2[1] <= 1) else (1 if (p1[1] <= 1 or p2[1] <= 1) else 2)
            pair_scores.append((demo, relevance, i, j, n1, n2))
    pair_scores.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    for cid, (_, _, _, _, n1, n2) in enumerate(pair_scores[:12], start=1):
        candidates.append(
            {
                "id": f"C{cid}",
                "kind": "correlation",
                "columns": [n1["name"], n2["name"]],
                "group": "",
                "test_options": ["pearson", "spearman"],
                "note": f"Monotonic/linear relationship between numeric variables '{n1['name']}' and '{n2['name']}'.",
            }
        )
    return candidates


def detect_footer_rows(df: pd.DataFrame) -> tuple[list[Any], list[str]]:
    """Find likely totals/summary rows in the trailing part of a table."""
    n = len(df)
    if n == 0:
        return [], []
    window = max(5, min(20, max(1, n // 10)))
    tail = df.tail(window)
    text_cols = _string_like_columns(tail)
    if not text_cols:
        return [], []
    mask = pd.Series(False, index=tail.index)
    for col in text_cols:
        s = tail[col].astype("string").str.strip()
        mask |= s.fillna("").map(lambda v: bool(_FOOTER_RE.match(str(v))))
    if not mask.any():
        return [], []
    rows = tail.loc[mask]
    examples: list[str] = []
    for _, row in rows.head(3).iterrows():
        cells = [_to_text(v) for v in row.tolist() if pd.notna(v)]
        examples.append(" | ".join(cells[:5])[:120])
    return list(rows.index), examples


def apply_ai_cleaning(
    df: pd.DataFrame,
    cleaning: dict[str, Any],
    actions: list[dict[str, Any]],
) -> tuple[pd.DataFrame, list[str]]:
    """Apply the model-approved extra cleaning rules conservatively."""
    df = df.copy()
    dropped_columns: list[str] = []
    if cleaning.get("drop_footer_rows"):
        rows, _ = detect_footer_rows(df)
        if rows:
            df = df.drop(index=rows)
            _add_action(
                actions,
                "footer_rows",
                "Summary/footer rows removed",
                len(rows),
                "Trailing TOTAL / summary rows identified as non-observations.",
            )
    if cleaning.get("drop_sparse_columns"):
        if len(df):
            missing_frac = df.isna().mean()
            sparse_cols = [
                str(c) for c in df.columns if float(missing_frac[c]) >= SPARSE_THRESHOLD
            ]
            if sparse_cols:
                df = df.drop(columns=sparse_cols)
                dropped_columns = sparse_cols
                _add_action(
                    actions,
                    "sparse_columns",
                    "Mostly-missing columns removed",
                    len(sparse_cols),
                    ", ".join(sparse_cols[:6]) + (" …" if len(sparse_cols) > 6 else ""),
                    columns=sparse_cols,
                )
    return df.reset_index(drop=True), dropped_columns
