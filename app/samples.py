"""Built-in demonstration datasets.

These are synthetic, realistically structured tables for trying the tool and
for end-to-end tests. The cardiology file deliberately includes a few messy
rows so the cleaning pipeline can be seen in action.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import SAMPLE_DIR


SAMPLE_INFO: list[dict[str, Any]] = [
    {
        "key": "cardiology",
        "title": "Cardiology pilot",
        "description": "A 180-patient comparison of a new anti-hypertensive against placebo, with cardiometabolic measures, lifestyle factors, and adverse events.",
        "file_name": "cardiology_pilot.csv",
        "file_type": "csv",
        "rows": 180,
        "columns": 15,
        "try_label": "Cardiology pilot · CSV",
        "highlights": ["180 patients", "2 arms", "A few messy rows to clean"],
        "note": "Synthetic demonstration data. Includes duplicate rows, a footer row, a constant column, and missing values.",
    },
    {
        "key": "iris",
        "title": "Iris morphometrics",
        "description": "Three flower species measured across four petal and sepal dimensions, with a measurement date.",
        "file_name": "iris_measurements.xlsx",
        "file_type": "xlsx",
        "rows": 120,
        "columns": 8,
        "try_label": "Iris study · XLSX",
        "highlights": ["120 flowers", "3 species", "Excel workbook"],
        "note": "Synthetic demonstration data based on the classic iris measurement structure. Single-sheet .xlsx workbook.",
    },
]


SAMPLES = {item["key"]: item for item in SAMPLE_INFO}


def _make_cardiology(path: Path) -> None:
    rng = np.random.default_rng(20261229)
    n = 180
    patient_id = [f"C-{i:04d}" for i in range(1, n + 1)]
    age = np.clip(np.rint(rng.normal(59, 9.6, n)), 38, 80).astype(int)
    sex = np.where(rng.random(n) < 0.5, "Female", "Male")
    treatment = np.array(["Drug"] * (n // 2) + ["Placebo"] * (n // 2))
    rng.shuffle(treatment)
    site = rng.choice(["North", "South", "West"], size=n, p=[0.36, 0.34, 0.30])
    smoking = rng.choice(["Never", "Former", "Current"], size=n, p=[0.48, 0.32, 0.20])
    is_male = (sex == "Male").astype(float)
    is_drug = (treatment == "Drug").astype(float)
    bmi = 25.1 + 2.0 * is_male + 0.035 * (age - 59) + rng.normal(0, 2.6, n)
    bmi = np.clip(np.round(bmi, 1), 18.0, 39.0)
    site_bp = np.select([site == "West", site == "South"], [1.8, -0.6], 0.0)
    systolic = (
        139.5
        + 5.0 * (age - 59) / 10
        - 10.8 * is_drug
        + 1.4 * (bmi - 26)
        - 1.0 * is_male
        + site_bp
        + rng.normal(0, 9.4, n)
    )
    systolic = np.clip(np.round(systolic), 100, 185)
    diastolic = (
        86.0
        + 2.6 * (age - 59) / 10
        - 5.3 * is_drug
        + 0.75 * (bmi - 26)
        + rng.normal(0, 6.4, n)
    )
    diastolic = np.clip(np.round(diastolic), 60, 112)
    cholesterol = (
        204.0
        + 0.85 * (age - 59)
        + 5.0 * is_male
        - 4.2 * is_drug
        + rng.normal(0, 25.0, n)
    )
    cholesterol = np.clip(np.round(cholesterol), 125, 315)
    heart_rate = (
        73.5
        - 1.35 * (bmi - 26)
        + 1.7 * (smoking == "Current")
        + 0.7 * (site == "West")
        + rng.normal(0, 7.3, n)
    )
    heart_rate = np.clip(np.round(heart_rate), 48, 108)
    p_event = np.where(treatment == "Drug", 0.075, 0.225) + 0.035 * (smoking == "Current")
    adverse = np.where(rng.random(n) < p_event, "Yes", "No")
    follow_up = rng.integers(8, 17, n)
    df = pd.DataFrame(
        {
            "patient_id": patient_id,
            "age": age,
            "sex": sex,
            "treatment": treatment,
            "site": site,
            "smoking": smoking,
            "bmi": bmi,
            "systolic_bp": systolic,
            "diastolic_bp": diastolic,
            "cholesterol": cholesterol,
            "heart_rate": heart_rate,
            "adverse_event": adverse,
            "follow_up_weeks": follow_up,
            "study_phase": "Phase II",
            "notes": pd.Series([None] * n, dtype="object"),
        }
    )
    # A little realistic missingness in measured variables.
    for col, count in [("systolic_bp", 3), ("bmi", 4), ("cholesterol", 5), ("heart_rate", 2)]:
        idx = rng.choice(n, size=count, replace=False)
        df.loc[idx, col] = np.nan
    # A mostly-empty free-text column.
    note_idx = rng.choice(n, size=22, replace=False)
    note_opts = ["Dose adjusted", "Missed visit", "Home BP log reviewed", "Mild dizziness reported", "Follow-up scheduled"]
    note_values = list(rng.choice(note_opts, size=len(note_idx)))
    df.loc[note_idx, "notes"] = pd.Series(note_values, index=note_idx, dtype="object")
    # Two exact duplicates and a trailing summary row.
    dup_rows = df.iloc[[7, 63]].copy()
    df = pd.concat([df, dup_rows], ignore_index=True)
    footer = {c: np.nan for c in df.columns}
    footer["patient_id"] = "OVERALL"
    footer["age"] = round(float(df["age"].mean()), 1)
    footer["systolic_bp"] = round(float(df["systolic_bp"].mean()), 1)
    footer["bmi"] = round(float(df["bmi"].mean()), 1)
    df = pd.concat([df, pd.DataFrame([footer])], ignore_index=True)
    df.to_csv(path, index=False)


def _make_iris(path: Path) -> None:
    rng = np.random.default_rng(20261230)
    specs = {
        "setosa": {"n": 40, "sl": 5.01, "sw": 3.42, "pl": 1.46, "pw": 0.25},
        "versicolor": {"n": 40, "sl": 5.94, "sw": 2.77, "pl": 4.26, "pw": 1.33},
        "virginica": {"n": 40, "sl": 6.59, "sw": 2.97, "pl": 5.55, "pw": 2.03},
    }
    rows: list[dict[str, Any]] = []
    for species, p in specs.items():
        n = p["n"]
        sl = np.clip(np.round(rng.normal(p["sl"], 0.34, n), 2), 4.0, 8.0)
        sw = np.clip(np.round(rng.normal(p["sw"], 0.31, n), 2), 1.9, 4.5)
        pl = np.clip(np.round(rng.normal(p["pl"], 0.36 if species != "setosa" else 0.15, n), 2), 0.8, 7.2)
        pw = np.clip(np.round(rng.normal(p["pw"], 0.16 if species != "setosa" else 0.08, n), 2), 0.05, 2.9)
        for i in range(n):
            rows.append(
                {
                    "species": species.capitalize(),
                    "sepal_length_cm": sl[i],
                    "sepal_width_cm": sw[i],
                    "petal_length_cm": pl[i],
                    "petal_width_cm": pw[i],
                }
            )
    df = pd.DataFrame(rows)
    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    df.insert(0, "sample_id", [f"I-{i:03d}" for i in range(1, len(df) + 1)])
    df["measured_by"] = "Field team"
    dates = pd.Timestamp("2024-03-04") + pd.to_timedelta(rng.integers(0, 48, len(df)), unit="D")
    df["measurement_date"] = dates
    df = df[
        [
            "sample_id",
            "species",
            "sepal_length_cm",
            "sepal_width_cm",
            "petal_length_cm",
            "petal_width_cm",
            "measured_by",
            "measurement_date",
        ]
    ]
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Iris measurements", index=False)
        ws = writer.sheets["Iris measurements"]
        for column_cells in ws.columns:
            letter = column_cells[0].column_letter
            max_len = max(len(str(c.value)) if c.value is not None else 0 for c in column_cells)
            ws.column_dimensions[letter].width = min(max(12, max_len + 3), 24)
        for cell in ws[1]:
            cell.font = cell.font.copy(bold=True)
        ws.freeze_panes = "A2"


def ensure_samples() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    targets = {
        "cardiology": _make_cardiology,
        "iris": _make_iris,
    }
    for info in SAMPLE_INFO:
        path = SAMPLE_DIR / info["file_name"]
        if not path.exists():
            targets[info["key"]](path)


def read_sample(key: str) -> tuple[bytes, dict[str, Any]]:
    if key not in SAMPLES:
        raise KeyError(key)
    ensure_samples()
    info = SAMPLES[key]
    path = SAMPLE_DIR / info["file_name"]
    return path.read_bytes(), info


def sample_catalog() -> list[dict[str, Any]]:
    ensure_samples()
    return [dict(item) for item in SAMPLE_INFO]
