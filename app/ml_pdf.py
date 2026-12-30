"""Standalone Model Performance Report PDF (reuses the Lumen editorial system)."""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .pdf_report import (  # shared editorial system
    BOTTOM_MARGIN,
    CONTENT_H,
    CONTENT_W,
    CORAL,
    COVER_DIM,
    COVER_MUTED,
    CREAM,
    GOLD,
    INK,
    LINE,
    MARGIN,
    MUTED,
    NAVY,
    PAGE_H,
    PAGE_W,
    PAPER,
    SANS,
    SANS_B,
    SERIF_B,
    SERIF_I,
    SOFT_CORAL,
    SOFT_CREAM,
    SOFT_GOLD,
    SOFT_TEAL,
    TEAL,
    TOP_MARGIN,
    WHITE,
    NumberedCanvas,
    _bullets,
    _callout,
    _chips,
    _cover_title_lines,
    _data_table,
    _esc,
    _fmt,
    _fmt_int,
    _header,
    _leaderboard_table,
    _metric_cards_ml,
    _ml_metric_table,
    _model_figure_boxes,
    _register_fonts,
    _styles,
    _wrap_lines,
)


def _draw_model_cover(c, doc, report: dict[str, Any]) -> None:
    ml = report["ml"]
    target_label = str(ml.get("target_label") or ml.get("target") or "target")
    narrative = ml.get("narrative") or {}
    best = ml.get("best_model") or {}
    ds = ml.get("dataset") or {}
    planner = ml.get("planner") or {}
    title = f"Predicting {target_label}"
    c.saveState()
    c.setTitle(f"{title} — Lumen model performance report")
    c.setAuthor("Lumen")
    c.setSubject("Tabular predictive model performance report")
    c.setCreator("Lumen")
    c.setFillColor(NAVY)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    c.saveState()
    for radius in (190, 148, 108):
        c.setStrokeColor(HexColor("#2A4263"))
        c.setLineWidth(0.8)
        c.circle(PAGE_W + 24, PAGE_H - 300, radius, fill=0, stroke=1)
    c.setFillColor(HexColor("#1B3152"))
    c.circle(PAGE_W - 32, 168, 108, fill=1, stroke=0)
    c.restoreState()
    c.saveState()
    c.setFillColor(CORAL)
    c.circle(PAGE_W - 58, 138, 14, fill=1, stroke=0)
    c.setFillColor(TEAL)
    c.circle(PAGE_W - 94, 154, 6, fill=1, stroke=0)
    c.setStrokeColor(COVER_DIM)
    c.setLineWidth(0.7)
    c.line(PAGE_W - 94, 196, PAGE_W - 40, 196)
    c.restoreState()

    # Brand lock-up
    cx, cy = MARGIN + 13, PAGE_H - 67
    c.setFillColor(CORAL)
    c.circle(cx, cy, 8.3, fill=1, stroke=0)
    c.setStrokeColor(CORAL)
    c.setLineWidth(1.7)
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        c.line(cx + 12.2 * math.cos(rad), cy + 12.2 * math.sin(rad), cx + 16.0 * math.cos(rad), cy + 16.0 * math.sin(rad))
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 13.5)
    c.drawString(MARGIN + 39, PAGE_H - 72, "LUMEN")
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 6.8)
    c.drawString(MARGIN + 39, PAGE_H - 85, "AUTOMATED STATISTICAL REPORTS")
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 72, "LOCAL AI  ·  PRIVATE BY DESIGN")

    # Kicker + title
    c.setFillColor(CORAL)
    c.setFont(SANS_B, 8.0)
    c.drawString(MARGIN, PAGE_H - 210, "MODEL PERFORMANCE REPORT")
    lines, size, leading = _cover_title_lines(title, PAGE_W - 2 * MARGIN - 70, max_lines=3)
    baseline = PAGE_H - 262
    c.setFillColor(CREAM)
    c.setFont(SERIF_B, size)
    for i, line in enumerate(lines):
        c.drawString(MARGIN, baseline - i * leading, line)
    last = baseline - (len(lines) - 1) * leading
    rule_y = last - 24
    c.setStrokeColor(CORAL)
    c.setLineWidth(2.4)
    c.line(MARGIN, rule_y, MARGIN + 46, rule_y)
    headline = narrative.get("headline") or "A predictive model for this table"
    hlines = _wrap_lines(headline, SERIF_I, 15.5, PAGE_W - 2 * MARGIN - 84)[:2]
    hy = rule_y - 30
    c.setFillColor(HexColor("#D9E1EC"))
    c.setFont(SERIF_I, 15.5)
    for i, line in enumerate(hlines):
        c.drawString(MARGIN, hy - i * 21, line)
    head_end = hy - (len(hlines) - 1) * 21
    meta = (
        f"Source: {report.get('file', {}).get('name', 'dataset')}  ·  "
        f"Task: {ml.get('task_label', ml.get('task', ''))}  ·  Best model: {best.get('name', '—')}"
    )
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 8.0)
    c.drawString(MARGIN, max(300, head_end - 28), meta)

    # Metric strip
    strip_y = 246
    c.setStrokeColor(HexColor("#314967"))
    c.setLineWidth(0.7)
    c.line(MARGIN, strip_y, PAGE_W - MARGIN, strip_y)
    cv_value = best.get("cv_mean")
    metrics = [
        (f"{_fmt_int(ds.get('rows_used', 0))}", "RECORDS MODELLED"),
        (f"{_fmt_int(ds.get('n_features', 0))}", "FEATURES USED"),
        (f"{_fmt_int(len(ml.get('leaderboard') or []))}", "MODELS COMPARED"),
        (f"{float(cv_value):.3f}" if cv_value is not None else "—", "BEST CV SCORE"),
    ]
    col_w = (PAGE_W - 2 * MARGIN) / 4
    for i, (value, label) in enumerate(metrics):
        x = MARGIN + i * col_w
        c.setFillColor(CREAM)
        c.setFont(SERIF_B, 27)
        c.drawString(x, strip_y - 46, value)
        c.setFillColor(COVER_MUTED)
        c.setFont(SANS_B, 6.5)
        c.drawString(x, strip_y - 62, label)
        if i > 0:
            c.setStrokeColor(HexColor("#2D4463"))
            c.setLineWidth(0.6)
            c.line(x - 12, strip_y - 63, x - 12, strip_y - 14)
    c.setStrokeColor(HexColor("#314967"))
    c.setLineWidth(0.7)
    c.line(MARGIN, 102, PAGE_W - MARGIN, 102)
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 7.2)
    try:
        generated = datetime.fromisoformat(str(ml.get("generated_at") or report.get("generated_at"))).astimezone()
        generated_label = generated.strftime("%d %B %Y")
    except Exception:
        generated_label = ""
    planner_label = planner.get("name") or "Rules-based planner"
    c.drawString(MARGIN, 82, f"Generated locally  ·  {generated_label}  ·  Planner: {str(planner_label)[:34]}")
    c.drawRightString(PAGE_W - MARGIN, 82, "Lumen  ·  Model Performance Report")
    c.restoreState()


def _draw_model_body_page(c, doc, report: dict[str, Any]) -> None:
    ml = report.get("ml") or {}
    target = str(ml.get("target_label") or ml.get("target") or "target")
    c.saveState()
    c.setFillColor(PAPER)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    c.setFillColor(CORAL)
    c.circle(MARGIN + 4, PAGE_H - 36, 3.2, fill=1, stroke=0)
    c.setFillColor(INK)
    c.setFont(SANS_B, 7.3)
    c.drawString(MARGIN + 13, PAGE_H - 38.5, "LUMEN")
    c.setFillColor(MUTED)
    c.setFont(SANS, 7.2)
    c.drawString(MARGIN + 56, PAGE_H - 38.5, "MODEL PERFORMANCE REPORT")
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 38.5, f"PREDICTING {target.upper()}"[:48])
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(MARGIN, PAGE_H - 49, PAGE_W - MARGIN, PAGE_H - 49)
    c.line(MARGIN, 46, PAGE_W - MARGIN, 46)
    c.setFillColor(MUTED)
    c.setFont(SANS, 7.1)
    c.drawString(MARGIN, 30, "Local AI  ·  Private by design  ·  Predictive model performance report")
    c.restoreState()


class _ModelDoc(BaseDocTemplate):
    def __init__(self, filename: str, report: dict[str, Any]):
        BaseDocTemplate.__init__(
            self,
            filename,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"Model performance: {report.get('report_title', 'Report')} — Lumen",
            author="Lumen",
            subject="Tabular predictive model performance report",
            creator="Lumen",
        )
        self.report = report
        cover_frame = Frame(0, 0, PAGE_W, PAGE_H, id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        body_frame = Frame(MARGIN, BOTTOM_MARGIN, CONTENT_W, CONTENT_H, id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame], onPage=lambda c, d: _draw_model_cover(c, d, self.report), pagesize=A4),
                PageTemplate(id="Body", frames=[body_frame], onPage=lambda c, d: _draw_model_body_page(c, d, self.report), pagesize=A4),
            ]
        )


def generate_model_pdf(report: dict[str, Any], directory: Path, output_path: Path) -> Path:
    """Generate the standalone model performance report PDF."""
    _register_fonts()
    S = _styles()
    ml = report.get("ml") if isinstance(report.get("ml"), dict) else None
    if not ml:
        raise ValueError("This report has no predictive model to document.")
    charts_dir = Path(directory) / "charts"
    ds = ml.get("dataset") or {}
    best = ml.get("best_model") or {}
    narrative = ml.get("narrative") or {}
    selection = ml.get("selection_metric") or {}
    planner = ml.get("planner") or {}
    task_source = {"user": "Your choice", "ai": "Local model", "heuristic": "Rules (heuristic)"}.get(ml.get("task_source"), str(ml.get("task_source") or "—"))
    models_source = {"ai": "Local model shortlist", "ai+fallback": "Model + rules fallback", "rules": "Rules shortlist"}.get(ml.get("models_source"), str(ml.get("models_source") or "—"))

    story: list[Any] = [NextPageTemplate("Body"), Spacer(1, 1), PageBreak()]

    # ---- 01 Overview --------------------------------------------------------
    story += _header("01 / Overview", "The model at a glance", S)
    story.append(Paragraph(_esc(narrative.get("summary", "")), S["lead"]))
    story.append(Spacer(1, 8))
    story.append(_metric_cards_ml(ml, S))
    story.append(Spacer(1, 12))
    story.append(
        _callout(
            "The winning model",
            f"{best.get('name', 'The best model')} ({best.get('family', '—')}) achieved the highest "
            f"{selection.get('label', 'cross-validation score')} and was evaluated once on the held-out test set "
            f"of {_fmt_int(ds.get('n_test'))} records. The leaderboard and diagnostic figures follow.",
            S,
            accent=TEAL,
        )
    )
    story.append(Spacer(1, 11))
    pos = ml.get("positive_class")
    class_text = (
        f"Positive class: {_esc(pos)}." if pos else ("Multiclass classification." if ml.get("task") == "classification" else "Continuous regression target.")
    )
    story.append(
        Paragraph(
            f"<b>Task:</b> {_esc(ml.get('task_label', ml.get('task')))} for <b>{_esc(ml.get('target_label', ml.get('target')))}</b>. {class_text} "
            f"<b>Data:</b> {_fmt_int(ds.get('rows_used'))} records modelled, {_fmt_int(ds.get('n_train'))} for training and {_fmt_int(ds.get('n_test'))} held out for testing; "
            f"{_fmt_int(ds.get('n_features'))} predictors ({_fmt_int(ds.get('n_numeric_features'))} numeric, {_fmt_int(ds.get('n_categorical_features'))} categorical). "
            f"<b>Winner:</b> {_esc(best.get('name', '—'))} from {_esc(best.get('family', '—'))}; {_fmt_int(len(ml.get('leaderboard') or []))} models compared.",
            S["body"],
        )
    )
    if ds.get("rows_dropped_missing_target"):
        story.append(Paragraph(f"{_fmt_int(ds.get('rows_dropped_missing_target'))} rows with a missing target were excluded before the split.", S["small"]))
    story.append(Spacer(1, 8))

    # ---- 02 Approach --------------------------------------------------------
    story += _header("02 / Approach", "How the model was chosen", S)
    story.append(
        _chips(
            ["Best model", "Task", "Target", "Selection metric"],
            [best.get("name", "—"), f"{ml.get('task_label', '—')} · {task_source}", ml.get("target_label", ml.get("target", "—")), selection.get("label", "Cross-validation")],
            [CONTENT_W * 0.27, CONTENT_W * 0.25, CONTENT_W * 0.22, CONTENT_W * 0.26],
            S,
        )
    )
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            f"Every candidate model was trained inside a complete preprocessing pipeline: numeric predictors were median-imputed and standardised; categorical predictors were most-frequent-imputed and one-hot encoded with rare or unseen categories ignored. "
            f"Model selection used {_esc(selection.get('label', 'cross-validation'))} on the training split only; the held-out test set was not used to choose the winner. "
            f"Shortlist source: {_esc(models_source)}. Planner: {_esc(planner.get('name') or 'rules-based')}"
            + (f" ({float(planner.get('latency_ms') or 0) / 1000:.1f} s)." if planner.get("latency_ms") is not None else "."),
            S["body"],
        )
    )
    if ml.get("task_reason"):
        story.append(Paragraph("<b>Why this task?</b> " + _esc(ml.get("task_reason")), S["small"]))
    story.append(
        KeepTogether(
            [
                CondPageBreak(160),
                Paragraph("Model leaderboard", S["h2"]),
                _leaderboard_table(ml, S),
                Spacer(1, 3),
                Paragraph(
                    "Winner chosen by highest mean cross-validation score. Test columns are shown for every model for reference and did not influence selection. "
                    "± SD is the standard deviation of fold scores.",
                    S["note"],
                ),
            ]
        )
    )
    metric_table = _ml_metric_table(ml, S)
    if metric_table is not None:
        story.append(CondPageBreak(140))
        story.append(Paragraph("Evaluation detail", S["h2"]))
        story.append(metric_table)
        story.append(Spacer(1, 3))
        story.append(
            Paragraph(
                "Training values score the fitted winner on the rows it learned from and are optimistic by construction; "
                "prefer the held-out column when judging generalisation. PR AUC is average precision.",
                S["note"],
            )
        )
    if ml.get("warnings"):
        story.append(Paragraph("Model notes & adjustments", S["h2"]))
        story += _bullets([_esc(w) for w in ml["warnings"][:8]], S, "bullet_small")
    story.append(Spacer(1, 8))

    # ---- 03 Evidence --------------------------------------------------------
    boxes = _model_figure_boxes(list(ml.get("charts") or []), charts_dir, S, max_h=286)
    if boxes:
        story += _header("03 / Evidence", "Performance on held-out data", S)
        story.append(
            Paragraph(
                "The figures below describe the winning model on the held-out test set, plus the cross-validation comparison that selected it. "
                "Captions explain what to look for in each figure.",
                S["body"],
            )
        )
        for box in boxes:
            story.append(KeepTogether([box, Spacer(1, 10)]))
        story.append(Spacer(1, 8))

    # ---- 04 Interpretation --------------------------------------------------
    story += _header("04 / Interpretation", "Reading the model with care", S)
    story.append(Paragraph("What this result does and does not mean", S["h2"]))
    story += _bullets([_esc(c) for c in narrative.get("caveats", [])], S, "bullet_small")
    story.append(Paragraph("Suggested next steps", S["h2"]))
    story += _bullets([_esc(n) for n in narrative.get("next_steps", [])], S, "bullet_small")
    if ml.get("feature_importance", {}).get("items"):
        story.append(CondPageBreak(95))
        story.append(Paragraph("Feature importance", S["h2"]))
        top = ml["feature_importance"]["items"][:8]
        story.append(
            Paragraph(
                "Permutation importance on the held-out test set ("
                + _esc(ml["feature_importance"].get("metric", "score"))
                + "): "
                + "; ".join(f"{_esc(it.get('label'))} {float(it.get('importance_mean') or 0):+.3f}" for it in top)
                + ".",
                S["small"],
            )
        )
        story.append(Paragraph("Correlated predictors can share or mask importance; importance is not causation.", S["note"]))
    excluded = ml.get("excluded_features") or []
    if excluded:
        story.append(Paragraph("Columns not used as predictors", S["h2"]))
        story += _bullets(
            [f"{_esc(x.get('label', x.get('name')))} — {_esc(x.get('reason', ''))}" for x in excluded[:12]],
            S,
            "bullet_small",
        )
    story.append(CondPageBreak(95))
    story.append(Paragraph("Model card", S["h2"]))
    features = [f.get("label") or f.get("name") for f in (ml.get("features") or [])]
    story.append(
        Paragraph(
            f"<b>Target:</b> {_esc(ml.get('target_label', ml.get('target')))} · <b>Task:</b> {_esc(ml.get('task_label', ml.get('task')))} · <b>Algorithm:</b> {_esc(best.get('name', '—'))} ({_esc(best.get('family', '—'))}). "
            f"<b>Predictors:</b> {_esc(', '.join(str(x) for x in features[:24]))}" + (" …" if len(features) > 24 else "") + ". "
            f"<b>Preprocessing:</b> numeric median imputation + standardisation; categorical most-frequent imputation + one-hot encoding. "
            f"<b>Selection:</b> {_esc(selection.get('label', 'cross-validation'))}, {ds.get('cv_folds', '—')} folds. "
            f"<b>Test size:</b> {_fmt_int(ds.get('n_test'))} records (test fraction {float(ds.get('test_size') or 0):.0%}). "
            f"<b>Artifact:</b> a joblib pipeline containing preprocessing and the fitted model is available from the web report; only load it if you trust its source.",
            S["small"],
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "This model performance report is generated automatically from the cleaned table. It documents a predictive workflow, not a causal analysis. "
            "Use independent data and domain review before deploying any model.",
            S["note"],
        )
    )
    story.append(Spacer(1, 10))
    story.append(Paragraph("End of model report", S["kicker"]))

    doc = _ModelDoc(str(output_path), report)
    doc.build(story, canvasmaker=NumberedCanvas)
    return output_path
