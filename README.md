# Lumen — from spreadsheet to statistical clarity

Lumen is a local, AI-assisted statistical reporting tool. Upload a CSV or Excel table and a small local model plans the analysis; a deterministic Python engine then cleans the data, selects sensible comparisons, checks assumptions, runs the tests, draws the charts, and composes a polished web report and a typeset PDF.

![Lumen home page](docs/screenshots/home-top.png)

Nothing is sent to a cloud. The language model runs through your local Ollama instance, and every number in the report is computed by SciPy/NumPy — never written by the model.

## Highlights

- **CSV, TSV, XLSX and XLS uploads** with delimiter/encoding detection, optional Excel sheet selection, and safe structural cleaning.
- **A real local classifier/planner**: `qwen3.5:2b` via Ollama reads a compact data profile, assigns column roles, decides on cleaning flags, and chooses analyses from a curated candidate menu.
- **Rigorous, transparent statistics**: Welch/Student t-tests, Mann–Whitney U, one-way ANOVA, Kruskal–Wallis, chi-square, Fisher's exact test, Pearson/Spearman correlation, assumption checks, sensitivity analyses, effect sizes, confidence intervals, Holm post-hoc comparisons, and Benjamini–Hochberg FDR correction.
- **A proper report, not a data dump**: executive summary with headline finding, AI plan and cleaning log, findings, test cards, interactive figures, numeric/categorical/date tables, data dictionary, limitations and next steps.
- **A designed PDF** with a cover, consistent typography, figures, tables and pagination.
- **A polished responsive web UI** with drag-and-drop upload, sample datasets, loading stages, recent reports, figure lightbox, and one-click PDF download.

## Quick start

The project folder already includes a working Windows virtual environment and two showcase reports.

1. Make sure Ollama is running (`ollama serve`, or the Ollama desktop app).
2. Double-click [`start_lumen.bat`](start_lumen.bat). It starts the server and opens `http://127.0.0.1:8000`.
3. Upload a CSV/Excel file, or choose **Cardiology pilot · CSV** / **Iris study · XLSX** in the upload card.

Or start it manually:

```powershell
cd D:\projects\auto-data-report
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000>.

The server is currently running at <http://127.0.0.1:8000> if you are reading this in the same session.

### Model

Lumen prefers `qwen3.5:2b` and falls back through other installed small models. On this machine it is installed:

```powershell
ollama list                  # should show qwen3.5:2b
ollama pull qwen3.5:2b       # only if it is missing
```

If Ollama is stopped or no supported model is installed, Lumen still works using a transparent rules-based planner. The UI and report clearly label the planner mode (`Local LLM`, `Partial rules fallback`, or `Rules fallback`), and the exact mode is recorded in each report.

## Using the app

### Home

- Drag a file onto the upload card or browse. Supported types: `.csv`, `.tsv`, `.xlsx`, `.xls` up to 50 MB.
- Excel workbooks default to their first sheet. Use **Excel options** to enter a sheet name (the second sheet is used if the name is not found, with a warning in the report).
- Try either built-in synthetic dataset:
  - **Cardiology pilot · CSV** — 180 patients, two treatment arms, cardiometabolic measures and adverse events. The file deliberately includes duplicate rows, a trailing `OVERALL` row, a mostly-empty notes column, and a constant column so cleaning is visible.
  - **Iris study · XLSX** — 120 flowers across three species with a measurement date and an Excel sheet named *Iris measurements*.
- Recent reports are stored locally; use **Open report**, the PDF icon, or the trash icon to remove a report.

### Report view

![Lumen report view](docs/screenshots/report-top.png)

The report is organised into:

1. **Executive summary** — narrative overview, headline finding, four key metrics.
2. **Analysis plan** — planner chips, focus, selected analyses, cleaning log, warnings, and a collapsible "working papers" area with column roles and data notes.
3. **Findings** — cards for tests that survived FDR correction.
4. **Figures** — chart cards with captions and a click-to-zoom lightbox.
5. **Statistical tests** — one card per test with summary, test statistic, p-value, FDR q-value, effect size, assumption checks, sensitivity analysis, post-hoc comparisons and the model's rationale.
6. **Data & descriptives** — numeric, categorical and date summaries plus a full data dictionary.
7. **Method & limitations** — caveats and suggested next steps.

More views: [plan details](docs/screenshots/report-plan-details.png) · [findings](docs/screenshots/report-findings.png) · [figures](docs/screenshots/report-figures.png) · [tests](docs/screenshots/report-tests.png) · [descriptives](docs/screenshots/report-data.png) · [method](docs/screenshots/report-method.png) · [Iris XLSX report](docs/screenshots/iris-top.png) · [mobile report](docs/screenshots/report-mobile-top.png).

### PDF

Use **Download PDF** in the masthead or sticky navigation. Example outputs generated by this build:

- [Cardiology pilot — sample PDF](docs/sample-report-cardiology.pdf) (14 pages)
- [Iris morphometrics — sample PDF](docs/sample-report-iris.pdf) (11 pages)

The PDF mirrors the web report: cover, executive summary, analysis plan and cleaning, findings, test cards with assumptions, all figures, descriptive tables, methodology, and appendix data dictionary. It is generated locally with ReportLab; no browser or external conversion service is needed.

## How Lumen works

```
CSV / Excel
   │
   ▼
read_table() ── encoding/delimiter/sheet detection
   │
   ▼
basic_clean() ── trim, drop empty columns/rows, repeated headers, exact duplicates
   │            coerce numeric text only when ≥90% of values parse
   ▼
profile_dataframe() ── column kinds, missingness, levels, skew, candidate menu
   │
   ▼
Qwen3.5 2B via Ollama ── JSON-schema structured plan
   │    • column roles           • cleaning flags
   │    • primary/secondary group candidates
   │    • association candidate  • 1–2 correlation candidates
   ▼
validation layer ── resolve IDs, enforce valid kinds/tests/levels,
   │               enforce one comparison per grouping factor,
   │               complete unfilled slots with labelled rule-based fallback
   ▼
apply_ai_cleaning() ── optional footer-row and sparse-column removal
   │
   ▼
revalidate_plan() ── recheck against the cleaned table
   │
   ▼
run_analysis() ── descriptives, assumption-aware tests, sensitivity,
   │              post-hoc, FDR q-values, correlations, plain-language summaries
   ▼
render_charts() ── matplotlib PNGs for web and PDF
   │
   ▼
generate_pdf() ── ReportLab PDF
   │
   ▼
report.json + charts/ + report.pdf + source copy in data/reports/<id>/
```

### The planner

**Model choice.** Lumen uses **Qwen3.5 2B** (2.7 GB, 4-bit via Ollama). It is small enough to run on the 4 GB RTX 3050 in this PC, follows structured-output instructions well, and is strong at classifying tabular columns. It is not asked to compute or narrate any numerical result.

**What the model sees.** A compact profile containing row count, each column's kind, missingness, unique count, numeric shape summaries, level counts for categorical/low-cardinality numeric columns, suspected footer rows, and a curated `candidate_analyses` menu. It never sees raw rows or p-values.

**What the model returns.** A JSON object with `focus`, `column_roles`, `cleaning`, and four slots (`primary_group`, `secondary_group`, `association`, `correlations`) filled by candidate IDs. Constrained decoding uses the JSON schema in [`app/llm.py`](app/llm.py).

**Why no fine-tuning was needed.** With schema-constrained decoding plus a deterministic validator, the base model produces a valid, useful plan without task-specific training. Fine-tuning a 2B model here would add a fragile artifact and make model swaps harder. The schema was deliberately shaped to enforce sensible diversity (one comparison per grouping factor, at most two group tests and two correlations) rather than trusting a small model to obey long free-form instructions. The candidate menu is curated to put clinical measurements before demographics. The model still makes semantic judgements — which factor is primary, which outcomes matter, which association is relevant — and its choices are shown in the report.

On this machine (RTX 3050 Laptop 4 GB, Ollama 0.40):

| Dataset | Model planning time | Plan produced | Outcome |
|---|---:|---|---|
| Cardiology pilot | ~18–25 s | Systolic BP by treatment; treatment × adverse event; systolic × diastolic and BMI × systolic correlations (all model-chosen); diastolic BP by sex (rule-completed) | 5 tests, 4 significant at q < 0.05 |
| Iris morphometrics | ~15–22 s | Sepal length by species (ANOVA) and sepal length × width (model-chosen); petal length × width (rule-completed) | 3 tests, 3 significant at q < 0.05 |

The exact plan, including which analyses came from the model and which were rule-completed, is stored in every report and visible in the UI and PDF. In the sample runs, Qwen chose the substantive primary comparisons; the validator skipped a repeated grouping factor and completed one or two leftover slots with rules. That partial fallback is reported as `ollama+fallback`, never hidden.

You can evaluate the live planner yourself:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_planner.py
```

If Ollama fails at any point, the whole pipeline degrades to a disclosure-labelled rules fallback. A report is never blocked by a model error.

### Cleaning rules

Always applied (safe, deterministic):

- Trim whitespace from headers and text cells; empty strings become missing.
- Remove completely empty columns and rows.
- Remove rows that repeat the header row.
- Remove exact duplicate rows, keeping the first occurrence.
- Convert numeric-looking text (for example `"1,204"`) when at least 90% of non-missing values parse; zero-padded codes stay categorical.

Proposed by the model, applied conservatively:

- Remove trailing `TOTAL` / `OVERALL` / `subtotal` summary rows, only if the detector finds them and the model sets `drop_footer_rows: true`.
- Remove columns with at least 50% missing values if the model sets `drop_sparse_columns: true`.

Identifiers, constants, free text, dates and mostly-missing fields are never used in tests. Every action and the row/column counts are recorded in the report.

### Statistical methods

- **Descriptives:** numeric — n, mean, SD (n−1), median, Q1, Q3, IQR, min, max, skewness, CV; categorical — n, unique, mode, share, top-level distribution; dates — range.
- **Two-group numeric comparisons:** Welch's t-test by default; Student's t-test only if Levene's test does not flag unequal variances (otherwise automatically switched to Welch and disclosed); Mann–Whitney U for rank-based plans.
- **Three-plus-group numeric comparisons:** one-way ANOVA or Kruskal–Wallis. Significant omnibus results get pairwise Welch t or Mann–Whitney comparisons with Holm adjustment. ANOVA/Kruskal sensitivity is shown when an assumption is flagged.
- **Categorical association:** Pearson chi-square test on the contingency table; switches to Fisher's exact test for a 2×2 table with an expected cell count below 5. Expected-count adequacy is reported.
- **Numeric relationships:** Pearson correlation with Fisher-z 95% CI, or Spearman rank correlation. A rank-based sensitivity check is shown when Pearson is used on clearly skewed variables. A correlation heatmap is always considered when at least two numeric measures are analysable.
- **Assumptions:** Shapiro–Wilk per group (D'Agostino K² above 5,000 observations), Levene's test (median-centred), expected-count checks. Results are shown as Pass / Flag / Info alongside each test.
- **Multiplicity:** two-sided planned tests; Benjamini–Hochberg false discovery rate across all successful planned tests; q-values drive significance at α = 0.05. Post-hoc pairwise tests are Holm-adjusted within the significant omnibus test.
- **Effect sizes:** Cohen's d, eta squared, epsilon squared, Cramér's V, rank-biserial correlation, Pearson r / Spearman ρ; magnitude labels are included.
- **Missing data:** complete-case analysis per test; n is reported for every comparison. No imputation is performed.
- **Narrative:** generated deterministically from computed results. The model's free-form structural note is not shown in reports; column-role explanations are deterministic factual descriptions.

## API

The FastAPI app is self-documenting via the code in [`app/main.py`](app/main.py); interactive docs are intentionally disabled. All endpoints are same-origin JSON unless noted.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | App and Ollama/model readiness |
| GET | `/api/samples` | Built-in sample dataset catalogue |
| POST | `/api/reports` | Multipart upload: `file` (required), `sheet` (optional) → report JSON |
| POST | `/api/samples/{key}/reports` | Generate a report from a built-in sample |
| GET | `/api/reports` | Recent report summaries |
| GET | `/api/reports/{id}` | Full report JSON |
| DELETE | `/api/reports/{id}` | Remove a local report folder |
| GET | `/api/reports/{id}/pdf` | Download the generated PDF |
| GET | `/api/reports/{id}/charts/{file}` | Generated chart PNG |

Example:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/reports `
  -F "file=@samples\cardiology_pilot.csv"

curl.exe -X POST http://127.0.0.1:8000/api/reports `
  -F "file=@samples\iris_measurements.xlsx" `
  -F "sheet=Iris measurements"
```

Errors return `{"detail":"..."}` with 400 (bad/unsupported data), 404 (missing report), 413 (over 50 MB), or 422 (malformed request). Uploads are capped at 50 MB and analysis at 250,000 rows (the first 250,000 are used with a warning).

## Project layout

```text
auto-data-report/
├─ app/
│  ├─ config.py        paths, limits, Ollama preferences
│  ├─ ingest.py        readers, cleaning, profiling, candidate menu
│  ├─ llm.py           Ollama client, schema, plan validation & fallbacks
│  ├─ stats_engine.py  descriptive + inferential statistics, narrative
│  ├─ charts.py        matplotlib figure renderer
│  ├─ pdf_report.py    ReportLab editorial PDF
│  ├─ samples.py       synthetic bundled datasets
│  ├─ service.py       end-to-end orchestration
│  ├─ storage.py       filesystem persistence
│  └─ main.py          FastAPI routes and static serving
├─ web/                self-contained HTML/CSS/JS frontend + fonts
├─ samples/            cardiology_pilot.csv, iris_measurements.xlsx
├─ scripts/            make_samples.py, smoke_test.py, evaluate_planner.py
├─ tests/              pytest suite (7 tests)
├─ data/reports/       generated reports (source, charts, JSON, PDF)
├─ docs/               sample PDFs and UI screenshots
├─ start_lumen.bat
├─ requirements.txt / requirements-dev.txt
└─ README.md
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Local Ollama endpoint |
| `OLLAMA_MODEL` | auto (prefers `qwen3.5:2b`) | Force one installed model tag |
| `LUMEN_DATA_DIR` | `./data` | Where report folders are stored |
| `LUMEN_LLM_TIMEOUT` | `240` | Planning timeout in seconds |

Server port is set in the manual Uvicorn command and in `start_lumen.bat`.

## Tests and verification

```powershell
# 7 unit/integration tests, with a fake planner (no Ollama needed, ~15 s):
.\.venv\Scripts\python.exe -m pytest tests\test_core.py -q

# Real end-to-end smoke test on both samples (uses Ollama; prints a summary and deletes its reports):
.\.venv\Scripts\python.exe scripts\smoke_test.py

# Force the rules-only path to check that fallback still works:
.\.venv\Scripts\python.exe scripts\smoke_test.py --fallback

# Inspect the live planner's choices, validation notes and tests without keeping reports:
.\.venv\Scripts\python.exe scripts\evaluate_planner.py
```

What was verified on this machine:

- Core pytest suite: cleaning, rule fallback, fixed-slot plan validation, legacy plan validation, FDR vs `statsmodels`, Welch p-value vs SciPy, chart-spec coverage, JSON serialisability, full sample reports with PDF parsing, XLSX workbook round-trip/analysis. **7 passed.**
- Live server against the real Qwen3.5 2B model: both bundled samples generated through the actual frontend; no console or page errors; all chart images loaded; PDF endpoints returned valid PDFs; mobile 390 px viewport had no horizontal overflow.
- API checks: health, report library, retrieval, 404, unsupported extension, empty file, header-only file, real `.xlsx` upload with a named sheet, PDF content header, chart content header, delete/cleanup.
- Headless Edge review: home, report (plan details, findings, figures, tests, descriptives, method), lightbox open/Escape, mobile top. The UI is self-contained: no CDN/JS libraries; fonts are OFL self-hosted files.
- PDFs visually reviewed page-by-page with rendered images.

Things not covered: real OS drag-and-drop/file-picker automation, Firefox/Safari rendering, network drop mid-analysis, and complex spreadsheet layouts (see limitations).

## Rebuilding the environment

The `.venv` folder is ready to use here. To recreate it on another machine:

```powershell
py -3.12 -m venv .venv          # Python 3.12+; this build was tested on 3.14
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3.5:2b
```

`requirements-dev.txt` adds pytest, httpx and statsmodels for the test suite.

## Limitations & responsible use

- Lumen is an **exploratory** report generator. It does not establish causation, adjust for confounding, handle complex survey designs, repeated measures, paired data, survival/time-series models, or pre-specify hypotheses.
- It targets ordinary rectangular tables: a single header row followed by observations. Merged cells, multi-row headers, multi-table sheets, heavy spreadsheet formatting, and exotic file layouts are out of scope. Only one sheet is analysed per report (first sheet, or the named sheet).
- Plans are automated. A 2B model can misclassify a column's semantic role, choose a less useful outcome, or omit a comparison; the schema and deterministic validator guarantee *structural* validity, not subject-matter judgement. The reviewable plan, assumption flags and fallback disclosures are there so a person can check the reasoning.
- On some runs the model leaves a slot unfilled or repeats a grouping factor. Lumen then completes up to two group, one association and two correlation slots with clearly labelled rules-based choices. Reports with this mixed mode show **Partial rules fallback**.
- FDR correction applies to the planned, successfully computed tests. It does not cover unplanned or post-hoc comparisons beyond the Holm adjustment shown within significant omnibus tests.
- Larger tables (above 250,000 rows) are analysed on the first 250,000 with a warning; uploads above 50 MB are rejected.
- Charts are static PNGs from matplotlib; there is no in-browser interactive chart editing or data-row browser. The UI has been verified in Chromium-based Edge; other modern browsers should work but were not run here.
- The bundled datasets are synthetic demonstration data, not real patient/biological records.

## Privacy & local data

- Uploaded files, charts, report JSON and PDFs are written only under `data/reports/<id>/` on this machine.
- The only network call in the application is to your configured local Ollama endpoint; the frontend loads no remote fonts, scripts or analytics, and makes no outbound requests.
- The model receives a summary profile, not raw rows. (For very small tables, a few example values can appear in the profile's categorical samples; raw rows are never sent anywhere off the machine.)
- Deleting a report through the UI removes its local folder. The app never sends data to an external service.

## Credits

- **UI fonts:** Fraunces and Manrope, self-hosted under the SIL Open Font License (license files in [`web/fonts/`](web/fonts)).
- **PDF fonts:** Segoe UI and Georgia from the local Windows installation, with built-in PDF-font fallbacks.
- **Stack:** FastAPI, Uvicorn, pandas, NumPy, SciPy, matplotlib, ReportLab, openpyxl, xlrd, pypdf, Pillow, Ollama/Qwen.

*Lumen is an automated analysis assistant. Read the methodology, caveats and assumption checks before acting on a finding.*
