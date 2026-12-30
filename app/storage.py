"""Simple filesystem persistence for generated reports."""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import REPORTS_DIR


REPORT_ID_RE = re.compile(r"^[a-f0-9]{12}$")


class ReportNotFound(LookupError):
    pass


def new_report_id() -> str:
    # Time-ordered prefix keeps folder listings readable; random suffix avoids collisions.
    import secrets

    return datetime.now(timezone.utc).strftime("%m%d%H%M") + secrets.token_hex(2)


def report_dir(report_id: str) -> Path:
    if not REPORT_ID_RE.match(report_id):
        raise ReportNotFound("Report not found.")
    return REPORTS_DIR / report_id


def save_report(report: dict[str, Any]) -> None:
    directory = report_dir(report["id"])
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "report.json"
    tmp = directory / "report.json.tmp"
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_report(report_id: str) -> dict[str, Any]:
    path = report_dir(report_id) / "report.json"
    if not path.exists():
        raise ReportNotFound("Report not found.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReportNotFound("Report could not be read.") from exc


def report_summary(report: dict[str, Any]) -> dict[str, Any]:
    ml = report.get("ml") if isinstance(report.get("ml"), dict) else None
    ml_best = (ml or {}).get("best_model") if isinstance((ml or {}).get("best_model"), dict) else {}
    return {
        "id": report["id"],
        "report_title": report.get("report_title", "Untitled report"),
        "created_at": report.get("created_at"),
        "file_name": (report.get("file") or {}).get("name", ""),
        "file_type": (report.get("file") or {}).get("file_type", ""),
        "rows_analyzed": (report.get("dataset") or {}).get("rows_analyzed", 0),
        "columns_analyzed": (report.get("dataset") or {}).get("columns_analyzed", 0),
        "n_tests": (report.get("significance") or {}).get("n_tests", 0),
        "n_significant": (report.get("significance") or {}).get("n_significant", 0),
        "model": (report.get("model") or {}).get("name"),
        "source": (report.get("model") or {}).get("source"),
        "headline": (report.get("narrative") or {}).get("headline"),
        "is_sample": bool(report.get("is_sample")),
        "pdf_url": report.get("pdf_url") if report.get("pdf_available") else None,
        "report_url": f"/#/report/{report['id']}",
        "has_ml": bool(ml),
        "ml_task": (ml or {}).get("task"),
        "ml_target": (ml or {}).get("target"),
        "ml_target_label": (ml or {}).get("target_label"),
        "ml_best_model": ml_best.get("name"),
        "ml_best_model_id": ml_best.get("id"),
        "model_report_url": (ml or {}).get("model_report_url") if (ml or {}).get("model_report_available") else None,
    }


def list_reports(limit: int | None = 12) -> list[dict[str, Any]]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, Any]] = []
    for child in REPORTS_DIR.iterdir():
        if not child.is_dir() or not REPORT_ID_RE.match(child.name):
            continue
        path = child / "report.json"
        if not path.exists():
            continue
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        summaries.append(report_summary(report))
    summaries.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return summaries if limit is None else summaries[:limit]


def delete_report(report_id: str) -> bool:
    directory = report_dir(report_id).resolve()
    root = REPORTS_DIR.resolve()
    if root not in directory.parents:
        raise ReportNotFound("Report not found.")
    if not directory.exists():
        return False
    shutil.rmtree(directory)
    return True


def safe_pdf_name(report: dict[str, Any]) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(report.get("report_title") or "report")).strip("_")
    slug = slug[:60] or "report"
    return f"Lumen_{slug}_{report['id']}.pdf"
