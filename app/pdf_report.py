"""Editorial-style PDF reports built with ReportLab."""

from __future__ import annotations

import html
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    HRFlowable,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .stats_engine import TEST_LABELS


PAGE_W, PAGE_H = A4
MARGIN = 46
TOP_MARGIN = 66
BOTTOM_MARGIN = 58
CONTENT_W = PAGE_W - 2 * MARGIN
CONTENT_H = PAGE_H - TOP_MARGIN - BOTTOM_MARGIN

INK = HexColor("#14213D")
NAVY = HexColor("#14213D")
DEEP_NAVY = HexColor("#0E1A30")
PAPER = HexColor("#FBFAF6")
CREAM = HexColor("#F4EFE6")
WHITE = HexColor("#FFFFFF")
CORAL = HexColor("#E26449")
TEAL = HexColor("#0F7C7A")
GOLD = HexColor("#C99534")
MUTED = HexColor("#6A7168")
LINE = HexColor("#E1DBD0")
SOFT_LINE = HexColor("#EAE4D9")
SOFT_TEAL = HexColor("#E8F1EF")
SOFT_CORAL = HexColor("#FBECE8")
SOFT_GOLD = HexColor("#FAF2E1")
SOFT_CREAM = HexColor("#F7F3EB")
COVER_MUTED = HexColor("#AAB7CA")
COVER_DIM = HexColor("#7F90A9")

SANS = "Helvetica"
SANS_B = "Helvetica-Bold"
SANS_I = "Helvetica-Oblique"
SANS_BI = "Helvetica-BoldOblique"
SERIF = "Times-Roman"
SERIF_B = "Times-Bold"
SERIF_I = "Times-Italic"
_FONTS_READY = False

KIND_LABELS = {
    "group": "Group comparison",
    "association": "Association",
    "correlation": "Correlation",
}
ROLE_GROUPS = {
    "outcome": "Outcomes",
    "group": "Grouping factors",
    "covariate": "Covariates",
    "identifier": "Identifiers",
    "datetime": "Dates & times",
    "ignore": "Excluded from testing",
}


def _register_fonts() -> None:
    global _FONTS_READY, SANS, SANS_B, SANS_I, SANS_BI, SERIF, SERIF_B, SERIF_I
    if _FONTS_READY:
        return
    _FONTS_READY = True
    fonts_dir = Path("C:/Windows/Fonts")
    files = {
        "LumenSans": "segoeui.ttf",
        "LumenSans-Bold": "segoeuib.ttf",
        "LumenSans-Semi": "seguisb.ttf",
        "LumenSans-Italic": "segoeuii.ttf",
        "LumenSans-BoldItalic": "segoeuiz.ttf",
        "LumenSerif": "georgia.ttf",
        "LumenSerif-Bold": "georgiab.ttf",
        "LumenSerif-Italic": "georgiai.ttf",
    }
    try:
        for name, filename in files.items():
            path = fonts_dir / filename
            if path.exists():
                pdfmetrics.registerFont(TTFont(name, str(path)))
        pdfmetrics.registerFontFamily(
            "LumenSans",
            normal="LumenSans",
            bold="LumenSans-Semi",
            italic="LumenSans-Italic",
            boldItalic="LumenSans-BoldItalic",
        )
        pdfmetrics.registerFontFamily(
            "LumenSerif",
            normal="LumenSerif",
            bold="LumenSerif-Bold",
            italic="LumenSerif-Italic",
            boldItalic="LumenSerif-Bold",
        )
        SANS, SANS_B, SANS_I, SANS_BI = "LumenSans", "LumenSans-Semi", "LumenSans-Italic", "LumenSans-BoldItalic"
        SERIF, SERIF_B, SERIF_I = "LumenSerif", "LumenSerif-Bold", "LumenSerif-Italic"
    except Exception:
        # Fall back to the PDF base-14 fonts if a font cannot be registered.
        SANS, SANS_B, SANS_I, SANS_BI = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"
        SERIF, SERIF_B, SERIF_I = "Times-Roman", "Times-Bold", "Times-Italic"


def _styles() -> dict[str, ParagraphStyle]:
    S: dict[str, ParagraphStyle] = {}
    S["body"] = ParagraphStyle(
        "body", fontName=SANS, fontSize=9.2, leading=14.0, textColor=INK, spaceAfter=5
    )
    S["body_tight"] = ParagraphStyle(
        "body_tight", parent=S["body"], spaceAfter=1
    )
    S["lead"] = ParagraphStyle(
        "lead", fontName=SERIF, fontSize=11.2, leading=17.2, textColor=INK, spaceAfter=8
    )
    S["small"] = ParagraphStyle(
        "small", fontName=SANS, fontSize=8.0, leading=11.5, textColor=MUTED, spaceAfter=3
    )
    S["note"] = ParagraphStyle(
        "note", fontName=SANS, fontSize=7.8, leading=11.0, textColor=MUTED, spaceAfter=2
    )
    S["kicker"] = ParagraphStyle(
        "kicker", fontName=SANS_B, fontSize=7.0, leading=9.5, textColor=CORAL, spaceAfter=2
    )
    S["h1"] = ParagraphStyle(
        "h1", fontName=SERIF_B, fontSize=21.0, leading=25.0, textColor=INK, spaceAfter=4
    )
    S["h2"] = ParagraphStyle(
        "h2", fontName=SERIF_B, fontSize=12.8, leading=16.5, textColor=INK, spaceBefore=8, spaceAfter=4
    )
    S["card_title"] = ParagraphStyle(
        "card_title", fontName=SERIF_B, fontSize=13.2, leading=16.5, textColor=INK, spaceAfter=3
    )
    S["finding_title"] = ParagraphStyle(
        "finding_title", fontName=SERIF_B, fontSize=15.0, leading=18.6, textColor=INK, spaceAfter=4
    )
    S["mini"] = ParagraphStyle(
        "mini", fontName=SANS_B, fontSize=6.6, leading=9.0, textColor=MUTED
    )
    S["mini_coral"] = ParagraphStyle(
        "mini_coral", parent=S["mini"], textColor=CORAL
    )
    S["badge_ok"] = ParagraphStyle(
        "badge_ok", fontName=SANS_B, fontSize=6.9, leading=9.0, textColor=TEAL, alignment=TA_RIGHT
    )
    S["badge_muted"] = ParagraphStyle(
        "badge_muted", parent=S["badge_ok"], textColor=MUTED
    )
    S["stat_value"] = ParagraphStyle(
        "stat_value", fontName=SERIF_B, fontSize=24.0, leading=27.0, textColor=INK
    )
    S["chip_value"] = ParagraphStyle(
        "chip_value", fontName=SANS_B, fontSize=7.8, leading=10.4, textColor=INK
    )
    S["chip_label"] = ParagraphStyle(
        "chip_label", fontName=SANS_B, fontSize=6.3, leading=8.3, textColor=MUTED
    )
    S["cell"] = ParagraphStyle(
        "cell", fontName=SANS, fontSize=7.3, leading=9.7, textColor=INK
    )
    S["cell_center"] = ParagraphStyle(
        "cell_center", parent=S["cell"], alignment=TA_CENTER
    )
    S["cell_right"] = ParagraphStyle(
        "cell_right", parent=S["cell"], alignment=TA_RIGHT
    )
    S["cell_header"] = ParagraphStyle(
        "cell_header", fontName=SANS_B, fontSize=6.7, leading=8.4, textColor=WHITE
    )
    S["cell_header_center"] = ParagraphStyle(
        "cell_header_center", parent=S["cell_header"], alignment=TA_CENTER
    )
    S["var"] = ParagraphStyle(
        "var", fontName=SANS_B, fontSize=7.6, leading=10.0, textColor=INK
    )
    S["var_sub"] = ParagraphStyle(
        "var_sub", fontName=SANS, fontSize=6.4, leading=8.2, textColor=MUTED
    )
    S["figure_title"] = ParagraphStyle(
        "figure_title", fontName=SERIF_B, fontSize=12.8, leading=16.0, textColor=INK, spaceAfter=2
    )
    S["bullet"] = ParagraphStyle(
        "bullet", fontName=SANS, fontSize=8.6, leading=12.8, textColor=INK,
        leftIndent=11, firstLineIndent=-11, spaceAfter=3
    )
    S["bullet_small"] = ParagraphStyle(
        "bullet_small", parent=S["bullet"], fontSize=8.0, leading=11.5
    )
    return S


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=False).replace("\n", " ").replace("\r", " ")


def _truncate(text: Any, limit: int) -> str:
    s = str(text or "")
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


def _fmt(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(f):
        return "—"
    ax = abs(f)
    if ax >= 1000:
        return f"{f:,.0f}"
    if ax >= 100:
        return f"{f:,.{max(1, digits - 1)}f}"
    return f"{f:,.{digits}f}"


def _fmt_int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def _p_only(p: Any) -> str:
    try:
        f = float(p)
    except (TypeError, ValueError):
        return "—"
    return "< 0.001" if f < 0.001 else f"= {f:.3f}"


def _status_mark(passed: Any) -> str:
    if passed is True:
        return '<font color="#0F7C7A"><b>PASS</b></font>'
    if passed is False:
        return '<font color="#C2553D"><b>FLAG</b></font>'
    return '<font color="#6A7168"><b>INFO</b></font>'


def _wrap_lines(text: str, font: str, size: float, max_width: float) -> list[str]:
    """Wrap text into lines that fit a canvas width."""
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        while pdfmetrics.stringWidth(word, font, size) > max_width:
            # Break a very long token at the largest fitting prefix.
            cut = len(word)
            while cut > 1 and pdfmetrics.stringWidth(word[:cut], font, size) > max_width:
                cut -= 1
            prefix, word = word[:cut], word[cut:]
            if current:
                lines.append(current)
                current = ""
            lines.append(prefix)
        trial = (current + " " + word).strip()
        if current and pdfmetrics.stringWidth(trial, font, size) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _cover_title_lines(title: str, max_width: float, max_lines: int = 3) -> tuple[list[str], float, float]:
    for size in (40, 37, 34, 31, 28, 25):
        leading = size * 1.12
        lines = _wrap_lines(title, SERIF_B, size, max_width)
        if len(lines) <= max_lines:
            return lines, size, leading
    lines, size, leading = lines[:max_lines], 25, 28.0
    if lines:
        while pdfmetrics.stringWidth(lines[-1] + "…", SERIF_B, size) > max_width and len(lines[-1]) > 3:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines, size, leading


class NumberedCanvas(canvas.Canvas):
    """Canvas that prints 'page / total' in the footer of body pages."""

    def __init__(self, *args: Any, **kwargs: Any):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self):  # noqa: N802 - ReportLab API
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self.saveState()
                self.setFont(SANS, 7.2)
                self.setFillColor(MUTED)
                self.drawRightString(PAGE_W - MARGIN, 30, f"{self._pageNumber - 1:02d} / {max(0, total - 1):02d}")
                self.restoreState()
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)


def _draw_cover(c: canvas.Canvas, doc: BaseDocTemplate, report: dict[str, Any]) -> None:
    title = report.get("report_title") or "Statistical report"
    c.saveState()
    c.setTitle(f"{title} — Lumen statistical report")
    c.setAuthor("Lumen")
    c.setSubject("Automated exploratory statistical report")
    c.setCreator("Lumen")

    c.setFillColor(NAVY)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)

    # Quiet geometric backdrop on the right edge.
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
    c.circle(PAGE_W - 115, 214, 15, fill=1, stroke=0)
    c.setFillColor(TEAL)
    c.circle(PAGE_W - 160, 250, 7, fill=1, stroke=0)
    c.setStrokeColor(COVER_DIM)
    c.setLineWidth(0.7)
    c.line(PAGE_W - 163, 300, PAGE_W - 58, 300)
    c.restoreState()

    # Brand lock-up.
    cx, cy = MARGIN + 13, PAGE_H - 67
    c.setFillColor(CORAL)
    c.circle(cx, cy, 8.3, fill=1, stroke=0)
    c.setStrokeColor(CORAL)
    c.setLineWidth(1.7)
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        c.line(
            cx + 12.2 * math.cos(rad), cy + 12.2 * math.sin(rad),
            cx + 16.0 * math.cos(rad), cy + 16.0 * math.sin(rad),
        )
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 13.5)
    c.drawString(MARGIN + 39, PAGE_H - 72, "LUMEN")
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 6.8)
    c.drawString(MARGIN + 39, PAGE_H - 85, "AUTOMATED STATISTICAL REPORTS")
    c.setFont(SANS, 6.8)
    c.setFillColor(COVER_MUTED)
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 72, "LOCAL AI  ·  PRIVATE BY DESIGN")

    # Kicker + title.
    c.setFillColor(CORAL)
    c.setFont(SANS_B, 8.0)
    c.drawString(MARGIN, PAGE_H - 210, "STATISTICAL REPORT")

    title_lines, title_size, title_leading = _cover_title_lines(title, PAGE_W - 2 * MARGIN - 70, max_lines=3)
    title_baseline = PAGE_H - 262
    c.setFillColor(CREAM)
    c.setFont(SERIF_B, title_size)
    for i, line in enumerate(title_lines):
        c.drawString(MARGIN, title_baseline - i * title_leading, line)
    last_baseline = title_baseline - (len(title_lines) - 1) * title_leading

    rule_y = last_baseline - 24
    c.setStrokeColor(CORAL)
    c.setLineWidth(2.4)
    c.line(MARGIN, rule_y, MARGIN + 46, rule_y)

    # Headline / why this report matters.
    headline = report.get("narrative", {}).get("headline") or "An exploratory statistical profile"
    head_lines = _wrap_lines(headline, SERIF_I, 15.5, PAGE_W - 2 * MARGIN - 84)[:2]
    hy = rule_y - 30
    c.setFillColor(HexColor("#D9E1EC"))
    c.setFont(SERIF_I, 15.5)
    for i, line in enumerate(head_lines):
        c.drawString(MARGIN, hy - i * 21, line)
    head_end = hy - (len(head_lines) - 1) * 21

    ds = report.get("dataset", {})
    file_info = report.get("file", {})
    model_info = report.get("model", {})
    meta = (
        f"Source: {_truncate(file_info.get('name', 'uploaded data'), 52)}  ·  "
        f"{_fmt_int(ds.get('rows_analyzed', 0))} records  ·  {_fmt_int(ds.get('columns_analyzed', 0))} variables"
    )
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 8.0)
    c.drawString(MARGIN, max(300, head_end - 28), meta)

    # Metrics strip.
    strip_y = 246
    c.setStrokeColor(HexColor("#314967"))
    c.setLineWidth(0.7)
    c.line(MARGIN, strip_y, PAGE_W - MARGIN, strip_y)
    metrics = [
        (f"{_fmt_int(ds.get('rows_analyzed', 0))}", "RECORDS ANALYSED"),
        (f"{_fmt_int(ds.get('columns_analyzed', 0))}", "VARIABLES ANALYSED"),
        (f"{_fmt_int(report.get('significance', {}).get('n_tests', 0))}", "PLANNED TESTS"),
        (f"{_fmt_int(report.get('significance', {}).get('n_significant', 0))}", "SIGNIFICANT AT FDR 5%"),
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

    # Footer.
    c.setStrokeColor(HexColor("#314967"))
    c.setLineWidth(0.7)
    c.line(MARGIN, 102, PAGE_W - MARGIN, 102)
    c.setFillColor(COVER_MUTED)
    c.setFont(SANS, 7.2)
    try:
        generated = datetime.fromisoformat(str(report.get("created_at"))).astimezone()
        generated_label = generated.strftime("%d %B %Y")
    except Exception:
        generated_label = ""
    planner_label = model_info.get("name") or "Rules-based fallback"
    c.drawString(MARGIN, 82, f"Generated locally  ·  {generated_label}  ·  Planner: {_truncate(planner_label, 30)}")
    c.drawRightString(PAGE_W - MARGIN, 82, "Lumen  ·  Statistical Fieldnotes")
    c.restoreState()


def _draw_body_page(c: canvas.Canvas, doc: BaseDocTemplate, report: dict[str, Any]) -> None:
    title = str(report.get("report_title") or "Statistical report")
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
    c.drawString(MARGIN + 56, PAGE_H - 38.5, "AUTOMATED STATISTICAL REPORT")
    c.drawRightString(PAGE_W - MARGIN, PAGE_H - 38.5, _truncate(title.upper(), 46))
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(MARGIN, PAGE_H - 49, PAGE_W - MARGIN, PAGE_H - 49)
    c.line(MARGIN, 46, PAGE_W - MARGIN, 46)
    c.setFillColor(MUTED)
    c.setFont(SANS, 7.1)
    c.drawString(MARGIN, 30, "Local AI  ·  Private by design  ·  Exploratory statistical report")
    c.restoreState()


def _header(kicker: str, title: str, S: dict[str, ParagraphStyle], blurb: str | None = None) -> list[Flowable]:
    items: list[Flowable] = [
        Spacer(1, 8),
        Paragraph(_esc(kicker).upper(), S["kicker"]),
        Paragraph(_esc(title), S["h1"]),
    ]
    if blurb:
        items.append(Spacer(1, 3))
        items.append(Paragraph(_esc(blurb), S["lead"]))
    items.extend([Spacer(1, 7), HRFlowable(width="100%", thickness=0.8, color=LINE, spaceBefore=0, spaceAfter=11)])
    return items


def _chips(
    labels: Sequence[str], values: Sequence[Any], widths: Sequence[float], S: dict[str, ParagraphStyle]
) -> Table:
    label_cells = [Paragraph(_esc(l).upper(), S["chip_label"]) for l in labels]
    value_cells = [Paragraph(_esc(v), S["chip_value"]) for v in values]
    table = Table([label_cells, value_cells], colWidths=list(widths), hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SOFT_CREAM),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 1), (-1, 1), 0),
                ("LINEBEFORE", (1, 0), (-1, -1), 0.5, LINE),
                ("BOX", (0, 0), (-1, -1), 0.5, SOFT_LINE),
            ]
        )
    )
    return table


def _cell(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def _data_table(
    data: list[list[Any]],
    col_widths: Sequence[float],
    S: dict[str, ParagraphStyle],
    *,
    header: bool = True,
    repeat: bool = True,
) -> Table:
    table = Table(data, colWidths=list(col_widths), repeatRows=1 if (header and repeat) else 0, hAlign="LEFT")
    commands: list[tuple[Any, ...]] = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, SOFT_LINE),
    ]
    if header:
        commands += [
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("LINEBELOW", (0, 0), (-1, 0), 1.0, NAVY),
        ]
    start = 1 if header else 0
    for r in range(start, len(data)):
        bg = WHITE if (r - start) % 2 == 0 else HexColor("#F7F3EB")
        commands.append(("BACKGROUND", (0, r), (-1, r), bg))
    table.setStyle(TableStyle(commands))
    return table


def _bullets(items: Iterable[str], S: dict[str, ParagraphStyle], style_key: str = "bullet") -> list[Flowable]:
    return [Paragraph(f"•&nbsp;&nbsp;{item}", S[style_key]) for item in items]


def _callout(
    title: str,
    body: str,
    S: dict[str, ParagraphStyle],
    *,
    accent: colors.Color = CORAL,
    bg: colors.Color = WHITE,
) -> Table:
    inner = [
        Paragraph(_esc(title), S["card_title"]),
        Paragraph(_esc(body), S["body"]),
    ]
    table = Table([[inner]], colWidths=[CONTENT_W], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("LINEBEFORE", (0, 0), (0, -1), 3.2, accent),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def _metric_cards(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> Table:
    ds = report.get("dataset", {})
    sig = report.get("significance", {})
    cards = [
        ("Records analysed", _fmt_int(ds.get("rows_analyzed", 0)), SOFT_CREAM, CORAL),
        ("Variables analysed", _fmt_int(ds.get("columns_analyzed", 0)), SOFT_TEAL, TEAL),
        ("Cells complete", f"{float(ds.get('completeness_pct') or 0):.1f}%", SOFT_GOLD, GOLD),
        ("Significant findings", f"{sig.get('n_significant', 0)} of {sig.get('n_tests', 0)}", SOFT_CORAL, CORAL),
    ]
    labels = [Paragraph(_esc(c[0]).upper(), S["chip_label"]) for c in cards]
    values = [Paragraph(_esc(c[1]), S["stat_value"]) for c in cards]
    table = Table([labels, values], colWidths=[CONTENT_W / 4] * 4, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 11),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("LINEBEFORE", (1, 0), (-1, -1), 0.5, LINE),
    ]
    for i, (_, _, bg, accent) in enumerate(cards):
        style.append(("BACKGROUND", (i, 0), (i, -1), bg))
        style.append(("LINEABOVE", (i, 0), (i, 0), 2.6, accent))
    table.setStyle(TableStyle(style))
    return table


def _section_summary(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    out += _header("01 / Overview", "Executive summary", S)
    out.append(Paragraph(_esc(report.get("narrative", {}).get("overview", "")), S["lead"]))
    out.append(Spacer(1, 8))
    out.append(_metric_cards(report, S))
    out.append(Spacer(1, 13))
    narrative = report.get("narrative", {})
    out.append(
        _callout(
            narrative.get("headline", "Report summary"),
            narrative.get("headline_note", ""),
            S,
            accent=CORAL if report.get("findings") else TEAL,
        )
    )
    out.append(Spacer(1, 14))
    return out


def _section_plan(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    out += _header("02 / Method in practice", "How the data was analysed", S)
    model = report.get("model", {})
    plan = report.get("plan", {})
    source = model.get("source")
    mode_label = {
        "ollama": "Local LLM + validation",
        "ollama+fallback": "Local LLM + rules fallback",
        "rules": "Rules fallback",
    }.get(source, str(source or "Unknown"))
    planner_label = model.get("name") or "Rules-based planner"
    latency = model.get("latency_ms")
    latency_label = f"{float(latency) / 1000:.1f} s" if latency is not None else "—"
    out.append(
        _chips(
            ["Planner", "Mode", "Planning time", "Column count"],
            [planner_label, mode_label, latency_label, f"{_fmt_int(report.get('dataset', {}).get('columns_analyzed', 0))} variables"],
            [CONTENT_W / 4] * 4,
            S,
        )
    )
    out.append(Spacer(1, 11))
    focus = plan.get("focus") or "Profile the dataset and test its most interpretable patterns."
    out.append(Paragraph("<b>Analytical focus.</b> " + _esc(focus), S["body"]))
    note = plan.get("planner_note")
    if note:
        out.append(Paragraph("<b>Planner note.</b> " + _esc(note), S["small"]))
    out.append(Spacer(1, 4))
    out.append(Paragraph("Selected analyses", S["h2"]))
    tests = report.get("tests", [])
    if tests:
        for i, t in enumerate(tests, start=1):
            origin = " <font color='#6A7168'>· rule-based fallback</font>" if t.get("origin") == "fallback" else ""
            out.append(
                Paragraph(
                    f"<b>{i:02d}.</b> <b>{_esc(KIND_LABELS.get(t.get('kind'), t.get('kind')))}:</b> "
                    f"{_esc(t.get('title'))} &nbsp;·&nbsp; {_esc(t.get('test_label'))}{origin}",
                    S["body"],
                )
            )
    else:
        out.append(Paragraph("No inferential analyses were selected; the report is descriptive.", S["body"]))

    out.append(Paragraph("Cleaning & data quality", S["h2"]))
    ds = report.get("dataset", {})
    out.append(
        Paragraph(
            f"{_fmt_int(ds.get('raw_rows'))} source records and {_fmt_int(ds.get('raw_columns'))} variables "
            f"→ <b>{_fmt_int(ds.get('rows_analyzed'))} records</b> and <b>{_fmt_int(ds.get('columns_analyzed'))} variables</b> analysed. "
            f"After cleaning, <b>{float(ds.get('completeness_pct') or 0):.1f}%</b> of cells are populated "
            f"({_fmt_int(ds.get('missing_cells'))} missing of {_fmt_int(ds.get('total_cells'))}).",
            S["body"],
        )
    )
    actions = report.get("cleaning", {}).get("actions", [])
    cleaning_bits = []
    for a in actions:
        if a.get("type") == "clean":
            cleaning_bits.append(_esc(a.get("label", "No structural cleaning needed")))
        else:
            count = a.get("count")
            count_text = ""
            if isinstance(count, int) and count > 0:
                kind = a.get("type", "")
                unit = "rows" if kind in {"empty_rows", "duplicate_rows", "repeated_headers", "footer_rows"} else "columns"
                if count == 1:
                    unit = unit[:-1]
                count_text = f" ({count} {unit})"
            cleaning_bits.append(_esc(a.get("label", "Cleaning step")) + count_text + f" — {_esc(a.get('detail', ''))}")
    if cleaning_bits:
        out += _bullets(cleaning_bits, S, "bullet_small")
    out.append(Spacer(1, 3))
    # Role summary
    by_role: dict[str, list[str]] = {}
    for d in report.get("data_dictionary", []):
        by_role.setdefault(d.get("role", "ignore"), []).append(d.get("label") or d.get("name", ""))
    role_bits = []
    for role in ["outcome", "group", "covariate", "identifier", "datetime", "ignore"]:
        names = by_role.get(role, [])
        if names:
            role_bits.append(f"<b>{_esc(ROLE_GROUPS.get(role, role))}:</b> {_esc(', '.join(names))}")
    if role_bits:
        out.append(CondPageBreak(110))
        out.append(Paragraph("Column roles", S["h2"]))
        for bit in role_bits:
            out.append(Paragraph(f"•&nbsp;&nbsp;{bit}", S["bullet_small"]))
    warnings = report.get("warnings") or []
    if warnings:
        out.append(CondPageBreak(100))
        out.append(Paragraph("Notes & adjustments", S["h2"]))
        for w in warnings[:7]:
            out.append(Paragraph(f"•&nbsp;&nbsp;{_esc(w)}", S["bullet_small"]))
    out.append(Spacer(1, 10))
    return out


def _section_findings(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    out += _header("03 / Signals", "What we found", S)
    findings = report.get("findings") or []
    if not findings:
        out.append(
            _callout(
                "No findings survived multiple-testing correction",
                report.get("narrative", {}).get("headline_note", ""),
                S,
                accent=TEAL,
            )
        )
        out.append(Spacer(1, 10))
        return out
    out.append(
        Paragraph(
            f"{len(findings)} of {report.get('significance', {}).get('n_tests', 0)} planned tests remained significant "
            f"after Benjamini–Hochberg correction (q < {report.get('significance', {}).get('alpha', 0.05):g}). "
            "Effect sizes and assumption checks follow below and in Section 04.",
            S["body"],
        )
    )
    out.append(Spacer(1, 4))
    shown = findings[:4]
    for i, f in enumerate(shown, start=1):
        inner_w = CONTENT_W - 28
        header = Table(
            [
                [
                    Paragraph(f"FINDING {i:02d}", S["kicker"]),
                    Paragraph('<font color="#0F7C7A"><b>SIGNIFICANT AFTER FDR</b></font>', S["badge_ok"]),
                ]
            ],
            colWidths=[inner_w * 0.55, inner_w * 0.45],
        )
        header.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        content: list[Flowable] = [
            header,
            Spacer(1, 3),
            Paragraph(_esc(f.get("title", "")), S["finding_title"]),
            Paragraph(_esc(f.get("summary", "")), S["body"]),
            Spacer(1, 2),
            _chips(
                ["Test", "P-value", "FDR q-value", "Effect size"],
                [f.get("test_label", ""), f.get("p_display", ""), f.get("q_display", ""), f.get("effect_display", "")],
                [inner_w * 0.33, inner_w * 0.19, inner_w * 0.22, inner_w * 0.26],
                S,
            ),
        ]
        card = Table([[item] for item in content], colWidths=[CONTENT_W], hAlign="LEFT")
        card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                    ("LINEBEFORE", (0, 0), (0, -1), 3.0, CORAL),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                    ("TOPPADDING", (0, 0), (-1, 0), 12),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                    ("TOPPADDING", (0, 1), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -2), 0),
                ]
            )
        )
        out.append(KeepTogether([card, Spacer(1, 10)]))
    if len(findings) > len(shown):
        out.append(
            Paragraph(
                f"The remaining {len(findings) - len(shown)} significant test{'s' if len(findings) - len(shown) != 1 else ''} "
                "are listed in Section 04.",
                S["small"],
            )
        )
    return out


def _test_card(t: dict[str, Any], S: dict[str, ParagraphStyle]) -> Table:
    inner_w = CONTENT_W - 28
    header = Table(
        [
            [
                Paragraph(f"TEST {t.get('index', 0):02d} &nbsp;·&nbsp; {_esc(KIND_LABELS.get(t.get('kind'), '')).upper()}", S["kicker"]),
                Paragraph(
                    '<font color="#0F7C7A"><b>SIGNIFICANT</b></font>'
                    if t.get("significant")
                    else '<font color="#6A7168"><b>NOT SIGNIFICANT</b></font>',
                    S["badge_ok"],
                ),
            ]
        ],
        colWidths=[inner_w * 0.58, inner_w * 0.42],
    )
    header.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    content: list[Flowable] = [
        header,
        Spacer(1, 3),
        Paragraph(_esc(t.get("title", "")), S["card_title"]),
    ]
    if t.get("adaptation_note"):
        content.append(Paragraph("<b>Adapted test.</b> " + _esc(t["adaptation_note"]), S["note"]))
    content.append(Paragraph(_esc(t.get("summary", "")), S["body"]))
    content.append(Spacer(1, 1))
    content.append(
        _chips(
            ["Test statistic", "P-value", "FDR q-value", "Effect size"],
            [t.get("statistic_display", ""), t.get("p_display", ""), t.get("q_display", ""), t.get("effect_display", "")],
            [inner_w * 0.31, inner_w * 0.19, inner_w * 0.22, inner_w * 0.28],
            S,
        )
    )
    content.append(Spacer(1, 6))
    for a in t.get("assumptions", []) or []:
        content.append(
            Paragraph(
                f"{_status_mark(a.get('passed'))}&nbsp;&nbsp;<b>{_esc(a.get('name', 'Assumption'))}.</b> {_esc(a.get('detail', ''))}",
                S["note"],
            )
        )
    sens = t.get("sensitivity")
    if sens:
        content.append(
            Paragraph(
                f"<b>Sensitivity check — {_esc(sens.get('label', ''))}.</b> p {_p_only(sens.get('p_value'))}; "
                f"statistic {_fmt(sens.get('statistic'))}. {_esc(sens.get('note', ''))}",
                S["note"],
            )
        )
    ph = t.get("posthoc")
    if ph and t.get("significant"):
        comps = ph.get("comparisons", [])
        sig_comps = [c for c in comps if c.get("significant")]
        if sig_comps:
            bits = []
            for comp in sig_comps[:4]:
                bits.append(
                    f"{_esc(comp.get('group_a'))} vs {_esc(comp.get('group_b'))} "
                    f"(p<sub>adj</sub> {_p_only(comp.get('p_adjusted'))})"
                )
            more = "" if len(sig_comps) <= 4 else f" and {len(sig_comps) - 4} more"
            content.append(
                Paragraph(
                    f"<b>Post-hoc ({_esc(ph.get('method', 'Holm'))}, {_esc(ph.get('pairwise_test', ''))}):</b> "
                    + "; ".join(bits) + more + ".",
                    S["note"],
                )
            )
        elif len(comps) > 0:
            content.append(Paragraph(f"<b>Post-hoc ({_esc(ph.get('method', 'Holm'))}):</b> no pairwise comparison was significant.", S["note"]))
    rationale = t.get("rationale")
    if rationale:
        content.append(Paragraph("<b>Why this test.</b> " + _esc(rationale), S["note"]))
    card = Table([[item] for item in content], colWidths=[CONTENT_W], hAlign="LEFT")
    card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, TEAL if t.get("significant") else HexColor("#CFC8BC")),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 0),
            ]
        )
    )
    return card


def _section_tests(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    tests = report.get("tests") or []
    sig = report.get("significance", {})
    intro = Paragraph(
        f"Two-sided tests were run on complete cases for each comparison. "
        f"Benjamini–Hochberg correction was applied across the {sig.get('n_tests', 0)} planned test"
        f"{'s' if sig.get('n_tests', 0) != 1 else ''}; significance is assessed at q < {float(sig.get('alpha', 0.05)):g}. "
        "Effect sizes and assumption checks are reported alongside every test.",
        S["body"],
    )
    heading = _header("04 / Inference", "Statistical tests", S) + [intro, Spacer(1, 4)]
    if not tests:
        out += heading
        out.append(_callout("No inferential tests available", "The table did not contain a suitable combination of numeric outcomes and grouping or paired measures.", S, accent=TEAL))
        return out
    cards = [_test_card(t, S) for t in tests]
    out.append(KeepTogether(heading + [cards[0]]))
    for card in cards[1:]:
        out.append(KeepTogether([card, Spacer(1, 10)]))
    return out


def _section_figures(report: dict[str, Any], S: dict[str, ParagraphStyle], charts_dir: Path) -> list[Flowable]:
    charts = report.get("charts") or []
    if not charts:
        return []
    boxes: list[Table] = []
    for i, chart in enumerate(charts, start=1):
        path = charts_dir / str(chart.get("file", ""))
        if not path.is_file():
            continue
        try:
            with PILImage.open(path) as im:
                iw, ih = im.size
            aspect = iw / max(1, ih)
            target_w = CONTENT_W - 4
            max_h = 286
            w = target_w
            h = w / aspect
            if h > max_h:
                h = max_h
                w = h * aspect
            image = Image(str(path), width=w, height=h, hAlign="CENTER")
        except Exception:
            continue
        block = [
            Paragraph(f"FIGURE {i:02d}", S["kicker"]),
            Paragraph(_esc(chart.get("title", "")), S["figure_title"]),
            Spacer(1, 4),
            image,
            Spacer(1, 5),
            Paragraph(_esc(chart.get("subtitle", "")), S["note"]),
            Paragraph(_esc(chart.get("caption", "")), S["small"]),
        ]
        box = Table([[block]], colWidths=[CONTENT_W], hAlign="LEFT")
        box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        boxes.append(box)
    if not boxes:
        return []
    out: list[Flowable] = []
    heading = _header("05 / Visual explorer", "Figures", S) + [Spacer(1, 1)]
    out.append(KeepTogether(heading + [boxes[0], Spacer(1, 10)]))
    for box in boxes[1:]:
        out.append(KeepTogether([box, Spacer(1, 10)]))
    return out


def _numeric_table(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    rows = report.get("descriptives", {}).get("numeric", [])
    if not rows:
        return []
    widths = [146, 28, 48, 45, 48, 45, 43, 45, 36]
    headers = ["Variable", "n", "Mean", "SD", "Median", "IQR", "Min", "Max", "Skew"]
    data: list[list[Any]] = [[_cell(h, S["cell_header_center"] if i else S["cell_header"]) for i, h in enumerate(headers)]]
    for r in rows:
        var_cell = [
            Paragraph(_esc(r.get("label", r.get("column", ""))), S["var"]),
        ]
        if r.get("label") != r.get("column"):
            var_cell.append(Paragraph(_esc(r.get("column", "")), S["var_sub"]))
        data.append(
            [
                var_cell,
                _cell(_fmt_int(r.get("n")), S["cell_center"]),
                _cell(_fmt(r.get("mean"), 2), S["cell_center"]),
                _cell(_fmt(r.get("std"), 2), S["cell_center"]),
                _cell(_fmt(r.get("median"), 2), S["cell_center"]),
                _cell(_fmt(r.get("iqr"), 2), S["cell_center"]),
                _cell(_fmt(r.get("min"), 2), S["cell_center"]),
                _cell(_fmt(r.get("max"), 2), S["cell_center"]),
                _cell(_fmt(r.get("skewness"), 2), S["cell_center"]),
            ]
        )
    return [_data_table(data, widths, S), Paragraph("SD uses the sample denominator (n − 1). IQR = Q3 − Q1. Skewness near zero suggests a roughly symmetric distribution; positive values indicate a right tail.", S["note"])]


def _categorical_table(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    rows = report.get("descriptives", {}).get("categorical", [])
    if not rows:
        return []
    widths = [116, 28, 40, 94, 198]
    headers = ["Variable", "n", "Levels", "Most common", "Distribution (top levels)"]
    data: list[list[Any]] = [[_cell(h, S["cell_header_center"] if i not in (0, 4) else S["cell_header"]) for i, h in enumerate(headers)]]
    for r in rows:
        var_cell = [Paragraph(_esc(r.get("label", r.get("column", ""))), S["var"])]
        if r.get("label") != r.get("column"):
            var_cell.append(Paragraph(_esc(r.get("column", "")), S["var_sub"]))
        top = r.get("top_levels", [])[:4]
        parts = []
        for lv in top:
            parts.append(f"{_truncate(lv.get('value', ''), 18)} {float(lv.get('share_pct') or 0):.1f}%")
        dist = " · ".join(parts)
        if int(r.get("unique", 0)) > len(top):
            dist += f" · +{int(r['unique']) - len(top)} more"
        data.append(
            [
                var_cell,
                _cell(_fmt_int(r.get("n")), S["cell_center"]),
                _cell(_fmt_int(r.get("unique")), S["cell_center"]),
                _cell(f"{_esc(r.get('mode', ''))} ({float(r.get('mode_pct') or 0):.1f}%)", S["cell"]),
                _cell(_esc(dist), S["cell"]),
            ]
        )
    return [_data_table(data, widths, S)]


def _datetime_table(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    rows = report.get("descriptives", {}).get("datetime", [])
    if not rows:
        return []
    widths = [170, 60, 110, 110]
    headers = ["Variable", "n", "Earliest", "Latest"]
    data: list[list[Any]] = [[_cell(h, S["cell_header_center"] if i else S["cell_header"]) for i, h in enumerate(headers)]]
    for r in rows:
        data.append(
            [
                _cell(_esc(r.get("label", r.get("column", ""))), S["var"]),
                _cell(_fmt_int(r.get("n")), S["cell_center"]),
                _cell(_esc(r.get("min") or "—"), S["cell_center"]),
                _cell(_esc(r.get("max") or "—"), S["cell_center"]),
            ]
        )
    return [_data_table(data, widths, S)]


def _section_descriptives(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    out += _header("06 / The numbers", "Descriptive statistics", S)
    num = _numeric_table(report, S)
    if num:
        out.append(CondPageBreak(105))
        out.append(Paragraph("Numeric measures", S["h2"]))
        out += num
        out.append(Spacer(1, 10))
    cat = _categorical_table(report, S)
    if cat:
        out.append(CondPageBreak(105))
        out.append(Paragraph("Categorical measures", S["h2"]))
        out += cat
        out.append(Spacer(1, 10))
    dt = _datetime_table(report, S)
    if dt:
        out.append(CondPageBreak(105))
        out.append(Paragraph("Dates & times", S["h2"]))
        out += dt
        out.append(Spacer(1, 10))
    if not num and not cat and not dt:
        out.append(_callout("No descriptive tables available", "No analysable numeric or categorical columns remained after cleaning.", S, accent=TEAL))
    return out


def _ml_value(value: Any, fmt: str | None) -> str:
    if value is None:
        return "—"
    try:
        f = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(f):
        return "—"
    if fmt == "percent":
        return f"{f * 100:.1f}%"
    if fmt == "percent_plain":
        return f"{f:.1f}%"
    if fmt == "decimal3":
        return f"{f:.3f}"
    if fmt == "number":
        ax = abs(f)
        if ax >= 1000:
            return f"{f:,.0f}"
        if ax >= 10:
            return f"{f:,.2f}"
        return f"{f:,.3f}"
    return f"{f:.3f}"


def _metric_cards_ml(ml: dict[str, Any], S: dict[str, ParagraphStyle]) -> Table:
    cards = list(ml.get("metrics_cards") or [])[:4]
    while len(cards) < 4:
        cards.append({"label": "", "value": None, "format": "decimal3", "hint": ""})
    bg = [SOFT_CREAM, SOFT_TEAL, SOFT_GOLD, SOFT_CORAL]
    accents = [CORAL, TEAL, GOLD, CORAL]
    label_cells = [Paragraph(_esc(c.get("label", "")).upper(), S["chip_label"]) for c in cards]
    value_cells = [Paragraph(_esc(_ml_value(c.get("value"), c.get("format"))), S["stat_value"]) for c in cards]
    hint_cells = [Paragraph(_esc(c.get("hint", "")), S["note"]) for c in cards]
    table = Table([label_cells, value_cells, hint_cells], colWidths=[CONTENT_W / 4] * 4, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 2),
        ("TOPPADDING", (0, 2), (-1, 2), 0),
        ("BOTTOMPADDING", (0, 2), (-1, 2), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("LINEBEFORE", (1, 0), (-1, -1), 0.5, LINE),
    ]
    for i in range(4):
        style.append(("BACKGROUND", (i, 0), (i, -1), bg[i]))
        style.append(("LINEABOVE", (i, 0), (i, 0), 2.6, accents[i]))
    table.setStyle(TableStyle(style))
    return table


def _leaderboard_table(ml: dict[str, Any], S: dict[str, ParagraphStyle]) -> Table:
    task = ml.get("task")
    rows = list(ml.get("leaderboard") or [])
    if task == "classification":
        headers = ["#", "Model", "Family", "CV AUC", "± SD", "Test acc.", "Test AUC", "Test F1"]
        widths = [18, 104, 82, 40, 30, 48, 46, 46]
        test_keys = ["accuracy", "roc_auc", "f1"]
        test_headers = ["Test acc.", "Test AUC", "Test F1"]
    else:
        headers = ["#", "Model", "Family", "CV R²", "± SD", "Test R²", "Test RMSE", "Test MAE"]
        widths = [18, 104, 82, 40, 30, 46, 48, 48]
        test_keys = ["r2", "rmse", "mae"]
        test_headers = ["Test R²", "Test RMSE", "Test MAE"]
    # Use the task-specific labels in positions 5–7.
    headers = headers[:5] + test_headers
    data: list[list[Any]] = [
        [_cell(h, S["cell_header_center"] if i not in (1, 2) else S["cell_header"]) for i, h in enumerate(headers)]
    ]
    for row in rows:
        tm = row.get("test_metrics") or {}
        cells: list[Any] = [
            _cell(_fmt_int(row.get("rank")), S["cell_center"]),
            _cell(_esc(row.get("name", "")), S["cell"]),
            _cell(_esc(row.get("family", "")), S["cell"]),
            _cell(_fmt(row.get("cv_mean"), 3), S["cell_center"]),
            _cell(_fmt(row.get("cv_std"), 3), S["cell_center"]),
        ]
        for key in test_keys:
            value = tm.get(key)
            if value is None:
                txt = "—"
            elif key in {"accuracy", "f1", "roc_auc", "r2"}:
                txt = f"{float(value):.3f}"
            else:
                v = float(value)
                txt = f"{v:,.3g}"
            cells.append(_cell(txt, S["cell_center"]))
        data.append(cells)
    table = _data_table(data, widths, S)
    best_id = (ml.get("best_model") or {}).get("id")
    for row in rows:
        if row.get("id") == best_id:
            best_rank = int(row.get("rank") or 0)
            table.setStyle(TableStyle([("BACKGROUND", (0, best_rank), (-1, best_rank), SOFT_CORAL)]))
            break
    return table


def _ml_metric_table(ml: dict[str, Any], S: dict[str, ParagraphStyle]) -> Table | None:
    """Training-vs-held-out table for the metrics beyond the four headline cards."""
    task = ml.get("task")
    test = ml.get("metrics") or {}
    train = ml.get("train_metrics") or {}
    positive = ml.get("positive_class") or test.get("positive_class") or ""

    defs: list[tuple[str, str, str]] = []
    if task == "regression":
        defs = [
            ("R²", "r2", "decimal3"),
            ("Explained variance", "explained_variance", "decimal3"),
            ("RMSE", "rmse", "number"),
            ("MAE", "mae", "number"),
            ("Median absolute error", "median_ae", "number"),
            ("Maximum error", "max_error", "number"),
            ("MAPE", "mape", "percent_plain"),
            ("Target mean", "target_mean", "number"),
            ("Target standard deviation", "target_std", "number"),
            ("Residual mean", "residual_mean", "number"),
            ("Residual standard deviation", "residual_std", "number"),
            ("Residual 5th percentile", "residual_p05", "number"),
            ("Residual 95th percentile", "residual_p95", "number"),
        ]
    elif task == "classification":
        suffix = "" if positive else " (macro)"
        defs = [
            ("Accuracy", "accuracy", "percent"),
            ("Balanced accuracy", "balanced_accuracy", "percent"),
            ("Precision" + suffix, "precision", "percent"),
            ("Recall" + suffix, "recall", "percent"),
            ("F1 score" + suffix, "f1", "percent"),
            ("ROC AUC" + suffix, "roc_auc", "decimal3"),
            ("Average precision (PR AUC)" + suffix, "average_precision", "decimal3"),
            ("Log loss", "log_loss", "number"),
        ]
        if positive:
            defs += [("F1 (macro)", "f1_macro", "percent"), ("ROC AUC (macro)", "roc_auc_macro", "decimal3")]
        else:
            defs += [("F1 (weighted)", "f1_weighted", "percent"), ("ROC AUC (weighted)", "roc_auc_weighted", "decimal3")]
        extra = [
            ("Brier score", "brier", "number"),
            ("Specificity", "specificity", "percent"),
            ("Negative predictive value", "negative_predictive_value", "percent"),
        ]
        for label, key, fmt in extra:
            if test.get(key) is not None or train.get(key) is not None:
                defs.append((label, key, fmt))
        defs += [
            ("Matthews correlation coefficient", "mcc", "number"),
            ("Cohen's kappa", "cohen_kappa", "number"),
        ]

    rows = [
        (label, key, fmt)
        for label, key, fmt in defs
        if test.get(key) is not None or train.get(key) is not None
    ]
    has_train = bool(train)
    if not rows:
        return None
    headers = ["Metric"] + (["Training"] if has_train else []) + ["Held-out test"]
    data: list[list[Any]] = [
        [_cell(h, S["cell_header_center"] if i else S["cell_header"]) for i, h in enumerate(headers)]
    ]
    for label, key, fmt in rows:
        cells = [_cell(_esc(label), S["cell"])]
        if has_train:
            cells.append(_cell(_ml_value(train.get(key), fmt), S["cell_center"]))
        cells.append(_cell(_ml_value(test.get(key), fmt), S["cell_center"]))
        data.append(cells)
    widths = [CONTENT_W - (240 if has_train else 120)] + ([120] if has_train else []) + [120]
    return _data_table(data, widths, S)


def _model_figure_boxes(
    charts: list[dict[str, Any]], charts_dir: Path, S: dict[str, ParagraphStyle], *, max_h: int = 262
) -> list[Table]:
    boxes: list[Table] = []
    for i, chart in enumerate(charts, start=1):
        path = charts_dir / str(chart.get("file", ""))
        if not path.is_file():
            continue
        try:
            with PILImage.open(path) as im:
                iw, ih = im.size
            aspect = iw / max(1, ih)
            target_w = CONTENT_W - 24
            w = target_w
            h = w / aspect
            if h > max_h:
                h = max_h
                w = h * aspect
            image = Image(str(path), width=w, height=h, hAlign="CENTER")
        except Exception:
            continue
        block = [
            Paragraph(f"MODEL FIGURE {i:02d}", S["kicker"]),
            Paragraph(_esc(chart.get("title", "")), S["figure_title"]),
            Spacer(1, 4),
            image,
            Spacer(1, 5),
            Paragraph(_esc(chart.get("subtitle", "")), S["note"]),
            Paragraph(_esc(chart.get("caption", "")), S["small"]),
        ]
        box = Table([[block]], colWidths=[CONTENT_W], hAlign="LEFT")
        box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        boxes.append(box)
    return boxes


def _section_ml(report: dict[str, Any], S: dict[str, ParagraphStyle], charts_dir: Path) -> list[Flowable]:
    ml = report.get("ml") if isinstance(report.get("ml"), dict) else None
    if not ml:
        return []
    out: list[Flowable] = []
    out += _header("07 / Predictive modelling", "Model performance", S)
    best = ml.get("best_model") or {}
    ds = ml.get("dataset") or {}
    planner = ml.get("planner") or {}
    selection = ml.get("selection_metric") or {}
    task_source = {"user": "Your choice", "ai": "Local model", "heuristic": "Rules (heuristic)"}.get(ml.get("task_source"), str(ml.get("task_source") or "—"))
    models_source = {"ai": "Local model shortlist", "ai+fallback": "Model + rules fallback", "rules": "Rules shortlist"}.get(ml.get("models_source"), str(ml.get("models_source") or "—"))
    out.append(
        _chips(
            ["Best model", "Task", "Target", "Models compared"],
            [best.get("name", "—"), f"{ml.get('task_label', '—')} · {task_source}", ml.get("target_label", ml.get("target", "—")), f"{len(ml.get('leaderboard') or [])}"],
            [CONTENT_W * 0.30, CONTENT_W * 0.25, CONTENT_W * 0.25, CONTENT_W * 0.20],
            S,
        )
    )
    out.append(Spacer(1, 11))
    narrative = ml.get("narrative") or {}
    out.append(_callout(narrative.get("headline", "Model summary"), narrative.get("summary", ""), S, accent=TEAL))
    out.append(Spacer(1, 11))
    out.append(_metric_cards_ml(ml, S))
    out.append(Spacer(1, 4))
    metric_scope = ml.get("positive_class")
    scope_note = (
        f"Classification metrics describe the positive class '{metric_scope}' unless marked as macro or balanced."
        if metric_scope
        else ("Classification metrics use macro averages across classes unless otherwise noted." if ml.get("task") == "classification" else "Regression metrics are on the original target scale.")
    )
    out.append(Paragraph(_esc(scope_note), S["note"]))
    out.append(Spacer(1, 5))
    out.append(Paragraph("How the winner was chosen", S["h2"]))
    out.append(
        Paragraph(
            f"<b>Selection metric:</b> {_esc(selection.get('label', 'Cross-validation'))}. "
            f"The cleaned table was split into {_fmt_int(ds.get('n_train'))} training records and {_fmt_int(ds.get('n_test'))} held-out test records "
            f"(test fraction {float(ds.get('test_size') or 0):.0%}, random seed {ds.get('random_state', 42)}); "
            f"{ds.get('cv_folds', '—')}-fold cross-validation was used on the training split only. "
            f"{_fmt_int(len(ml.get('leaderboard') or []))} models across {len({r.get('family') for r in (ml.get('leaderboard') or [])})} families were compared. "
            f"Task source: {_esc(task_source)}; model shortlist: {_esc(models_source)}"
            + (f"; planner latency {float(planner.get('latency_ms') or 0) / 1000:.1f} s" if planner.get("latency_ms") is not None else "")
            + ".",
            S["body"],
        )
    )
    reason = ml.get("task_reason")
    if reason:
        out.append(Paragraph("<b>Task reasoning.</b> " + _esc(reason), S["small"]))
    if ds.get("rows_dropped_missing_target"):
        out.append(Paragraph(f"{_fmt_int(ds.get('rows_dropped_missing_target'))} rows with a missing target were excluded before modelling.", S["note"]))
    out.append(Spacer(1, 4))
    out.append(
        KeepTogether(
            [
                CondPageBreak(150),
                Paragraph("Model leaderboard", S["h2"]),
                _leaderboard_table(ml, S),
                Spacer(1, 3),
                Paragraph(
                    "The winner is the model with the highest mean cross-validation score on the training split. "
                    "Test columns are shown for all models for reference; they did not influence model selection.",
                    S["note"],
                ),
            ]
        )
    )
    out.append(Spacer(1, 7))
    metric_table = _ml_metric_table(ml, S)
    if metric_table is not None:
        out.append(CondPageBreak(140))
        out.append(Paragraph("Evaluation detail", S["h2"]))
        out.append(metric_table)
        out.append(Paragraph(
            "Training values score the fitted winner on the rows it learned from and are optimistic by construction; "
            "prefer the held-out column when judging generalisation. PR AUC is average precision.",
            S["note"],
        ))
        out.append(Spacer(1, 7))
    out.append(Paragraph("Reading the model", S["h2"]))
    caveats = narrative.get("caveats") or []
    if caveats:
        out += _bullets([_esc(c) for c in caveats[:3]], S, "bullet_small")
    ml_warnings = ml.get("warnings") or []
    if ml_warnings:
        out.append(Paragraph("Model notes & adjustments", S["h2"]))
        out += _bullets([_esc(w) for w in ml_warnings[:6]], S, "bullet_small")
    excluded = ml.get("excluded_features") or []
    if excluded:
        out.append(Spacer(1, 2))
        out.append(Paragraph("<b>Not used as predictors:</b> " + _esc(", ".join(f"{x.get('label', x.get('name'))} ({x.get('reason')})" for x in excluded[:8])), S["small"]))
    out.append(Spacer(1, 5))
    boxes = _model_figure_boxes(list(ml.get("charts") or []), charts_dir, S)
    if boxes:
        out.append(CondPageBreak(160))
        out.append(Paragraph("Model figures", S["h2"]))
        out.append(Spacer(1, 1))
        for box in boxes:
            out.append(KeepTogether([box, Spacer(1, 10)]))
    out.append(Spacer(1, 6))
    if ml.get("model_report_available"):
        out.append(
            Paragraph(
                "A standalone Model Performance Report PDF with the same leaderboard, figures and interpretation is available from the web report alongside this full report.",
                S["note"],
            )
        )
    return out


def _section_method(report: dict[str, Any], S: dict[str, ParagraphStyle], number: str = "07") -> list[Flowable]:
    out: list[Flowable] = []
    out += _header(f"{number} / Reading with care", "Method, limitations & next steps", S)
    narrative = report.get("narrative", {})
    sig = report.get("significance", {})
    method_paras = [
        "Lumen starts with deterministic structural cleaning: headers and strings are trimmed, empty columns and rows, repeated header rows, and exact duplicate rows are removed, and numeric text is coerced only when at least 90% of values parse. Two optional cleaning decisions — removing trailing TOTAL/summary rows and columns with at least 50% missing values — are proposed by the local language model and applied only when clearly applicable. The model never sees raw p-values and never writes a number into this report.",
        "The local model classifies each column by statistical role and proposes a short list of standard analyses. Every proposal is validated against the profiled columns: numeric outcomes must exist and have enough complete values, grouping columns must have 2–8 usable levels, association tests require two categorical variables, and correlation tests require two numeric variables. Duplicate or invalid suggestions are dropped and disclosed.",
        "Group means are compared with Welch's t-test by default; Student's t-test is used only when Levene's test does not flag unequal variances, otherwise the test is automatically switched to Welch and the change is disclosed. Mann–Whitney U and Kruskal–Wallis are used for rank-based comparisons. Categorical associations use the chi-square test, switching to Fisher's exact test for 2×2 tables with small expected counts. Correlations are Pearson by default and Spearman when requested or when skew is strong. Pairwise post-hoc tests use Holm adjustment after a significant omnibus test. When a parametric assumption is flagged, a rank-based sensitivity test is shown.",
        f"All planned p-values are two-sided and adjusted for multiplicity using the Benjamini–Hochberg false discovery rate; significance is assessed at q < {float(sig.get('alpha', 0.05)):g}. Effect sizes (Cohen's d, eta squared, epsilon squared, Cramér's V, rank-biserial correlation, or Pearson/Spearman coefficients) are reported so that practical magnitude can be judged alongside statistical significance.",
    ]
    for p in method_paras:
        out.append(Paragraph(p, S["body"]))
    if isinstance(report.get("ml"), dict):
        out.append(
            Paragraph(
                "The optional predictive model is handled as a separate workflow: numeric features are median-imputed and standardised, categorical features are most-frequent-imputed and one-hot encoded with rare/unknown levels ignored, and every candidate model is trained inside a full preprocessing pipeline. Models are compared and selected only by cross-validation on the training split; the winner — and each candidate for reference in the leaderboard — is also scored on a held-out test set (20%, or a slightly larger stratified test set for small multiclass targets) that does not influence selection. Permutation importance is measured on the held-out test set. The local model chooses the task, positive class (binary classification) and a shortlist of model families; it never computes metrics. Results are predictive associations, not causal effects, and require external validation before deployment.",
                S["body"],
            )
        )
    out.append(Paragraph("Limitations", S["h2"]))
    out += _bullets([_esc(c) for c in narrative.get("caveats", [])], S, "bullet_small")
    out.append(Paragraph("Suggested next steps", S["h2"]))
    out += _bullets([_esc(n) for n in narrative.get("next_steps", [])], S, "bullet_small")
    out.append(Spacer(1, 6))
    out.append(Paragraph("This report was generated automatically and is intended for exploratory understanding. It is not a substitute for a pre-specified analysis plan, domain review, or causal study design.", S["note"]))
    return out


def _section_dictionary(report: dict[str, Any], S: dict[str, ParagraphStyle]) -> list[Flowable]:
    out: list[Flowable] = []
    out += _header("Appendix A", "Data dictionary & column roles", S)
    rows = report.get("data_dictionary") or []
    if not rows:
        return out
    widths = [104, 46, 62, 30, 42, 175]
    headers = ["Column", "Type", "Role", "Uniq.", "Missing", "Why this role"]
    data: list[list[Any]] = [[_cell(h, S["cell_header_center"] if i in (1, 2, 3, 4) else S["cell_header"]) for i, h in enumerate(headers)]]
    for r in rows:
        var_cell = [Paragraph(_esc(r.get("name", "")), S["var"])]
        if r.get("label") and r.get("label") != r.get("name"):
            var_cell.append(Paragraph(_esc(r.get("label", "")), S["var_sub"]))
        kind = str(r.get("kind") or "")
        kind_label = {"numeric": "Numeric", "categorical": "Categorical", "datetime": "Date/time", "text": "Text"}.get(kind, kind.title())
        role_label = str(r.get("role_label") or r.get("role") or "")
        if r.get("role_source") == "ai":
            role_label += " *"
        data.append(
            [
                var_cell,
                _cell(_esc(kind_label), S["cell_center"]),
                _cell(_esc(role_label), S["cell_center"]),
                _cell(_fmt_int(r.get("unique", 0)), S["cell_center"]),
                _cell(f"{_fmt_int(r.get('missing', 0))} ({float(r.get('missing_pct') or 0):.1f}%)", S["cell_center"]),
                _cell(_esc(r.get("role_reason", "")), S["cell"]),
            ]
        )
    out.append(_data_table(data, widths, S))
    out.append(Spacer(1, 4))
    out.append(Paragraph("* Role assigned or confirmed by the local model; other roles use deterministic typing rules.", S["note"]))
    out.append(Spacer(1, 12))
    out.append(Paragraph("End of report", S["kicker"]))
    return out


class _Doc(BaseDocTemplate):
    def __init__(self, filename: str, report: dict[str, Any], **kw: Any):
        BaseDocTemplate.__init__(
            self,
            filename,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=f"{report.get('report_title', 'Report')} — Lumen",
            author="Lumen",
            subject="Automated exploratory statistical report",
            creator="Lumen",
            **kw,
        )
        self.report = report
        cover_frame = Frame(0, 0, PAGE_W, PAGE_H, id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        body_frame = Frame(MARGIN, BOTTOM_MARGIN, CONTENT_W, CONTENT_H, id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame], onPage=lambda c, d: _draw_cover(c, d, self.report), pagesize=A4),
                PageTemplate(id="Body", frames=[body_frame], onPage=lambda c, d: _draw_body_page(c, d, self.report), pagesize=A4),
            ]
        )


def generate_pdf(report: dict[str, Any], directory: Path, output_path: Path) -> Path:
    """Build and save the PDF for a report. Returns the output path."""
    _register_fonts()
    S = _styles()
    charts_dir = Path(directory) / "charts"
    story: list[Flowable] = [NextPageTemplate("Body"), Spacer(1, 1), PageBreak()]
    story += _section_summary(report, S)
    story += _section_plan(report, S)
    story += _section_findings(report, S)
    story += _section_tests(report, S)
    story += _section_figures(report, S, charts_dir)
    story += _section_descriptives(report, S)
    has_ml = isinstance(report.get("ml"), dict)
    if has_ml:
        story += _section_ml(report, S, charts_dir)
    story += _section_method(report, S, number="08" if has_ml else "07")
    story += _section_dictionary(report, S)
    doc = _Doc(str(output_path), report)
    doc.build(story, canvasmaker=NumberedCanvas)
    return output_path
