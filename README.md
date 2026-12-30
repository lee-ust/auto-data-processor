# Lumen — from spreadsheet to statistical clarity

Lumen is a local, AI-assisted data-analysis tool. Upload a CSV or Excel table and a small local model plans the analysis; a deterministic Python engine then cleans the data, selects sensible comparisons, checks assumptions, runs the tests, draws the charts, and composes a polished web report and typeset PDF. Optionally, choose a target column and let Lumen train and compare common tabular **classification** or **regression** models, then generate a model performance report with accuracy/AUC, leaderboards, ROC curves and diagnostics. Every trained model can then be tried in the report's interactive predictor with your own feature values.

![Lumen home page](docs/screenshots/home-top.png)

Nothing is sent to a cloud. The language model runs through your local Ollama instance, and every number in the report is computed by SciPy/NumPy/scikit-learn — never written by the model.

## Highlights

- **CSV, TSV, XLSX and XLS uploads up to 250 MB** with delimiter/encoding detection, optional Excel sheet selection, and safe structural cleaning.
- **A real local classifier/planner**: `qwen3.5:2b` via Ollama reads a compact data profile, assigns column roles, decides on cleaning flags, and chooses analyses from a curated candidate menu.
- **Rigorous, transparent statistics**: Welch/Student t-tests, Mann–Whitney U, one-way ANOVA, Kruskal–Wallis, chi-square, Fisher's exact test, Pearson/Spearman correlation, assumption checks, sensitivity analyses, effect sizes, confidence intervals, Holm post-hoc comparisons, and Benjamini–Hochberg FDR correction.
- **A proper report, not a data dump**: executive summary with headline finding, AI plan and cleaning log, findings, test cards, interactive figures, numeric/categorical/date tables, data dictionary, limitations and next steps.
- **A designed PDF** with a cover, consistent typography, figures, tables and pagination.
- **A polished responsive web UI** with drag-and-drop upload, sample datasets, loading stages, recent reports, figure lightbox, and one-click PDF download.
- **Built for larger tables**: uploads up to 250 MB, up to 1,000,000 analysed rows, fast C-engine CSV parsing, and model comparisons that use up to 20,000 sampled rows instead of a small fixed subset.
- **Optional predictive modelling on tabular data**: after loading a file (or later from any report), pick a target and let the local model identify the task and select a diverse shortlist of 5–8 common classifiers or regressors. Lumen compares them with proper preprocessing and cross-validation, picks the winner, evaluates it once on a held-out test set, and produces a model performance section plus a standalone **Model Performance Report PDF**, ROC/AUC and other charts, and a downloadable joblib pipeline. If a candidate fails, backups from the validated catalog are tried automatically, and the real reasons are retained. A **Try the model** panel then runs the saved pipeline on a hypothetical record and shows the predicted class with its probabilities, or the estimated numeric value. Training-vs-held-out metrics and per-fold CV scores are included.

## Quick start

The project folder already includes a working Windows virtual environment, two showcase datasets, and example reports with and without predictive models.

1. Make sure Ollama is running (`ollama serve`, or the Ollama desktop app).
2. Double-click [`start_lumen.bat`](start_lumen.bat). It starts the server and opens `http://127.0.0.1:8000`.
3. Upload a CSV/Excel file, or choose **Cardiology pilot · CSV** / **Iris study · XLSX** in the upload card. After the preview loads you can optionally switch on **Train a predictive model**, choose a target and task, and run the analysis. Target options are offered in recommended order; you can override the suggestion.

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

- Drag a file onto the upload card or browse. Supported types: `.csv`, `.tsv`, `.xlsx`, `.xls` up to 250 MB (analysis works on the first 1,000,000 rows, with a warning if the table is larger).
- Excel workbooks default to their first sheet. Use **Excel options** to enter a sheet name (the second sheet is used if the name is not found, with a warning in the report).
- Try either built-in synthetic dataset:
  - **Cardiology pilot · CSV** — 180 patients, two treatment arms, cardiometabolic measures and adverse events. The file deliberately includes duplicate rows, a trailing `OVERALL` row, a mostly-empty notes column, and a constant column so cleaning is visible.
  - **Iris study · XLSX** — 120 flowers across three species with a measurement date and an Excel sheet named *Iris measurements*.
- **Optional predictive model:** once a file or sample is loaded, Lumen previews the columns and offers a target picker. Turn on *Train a predictive model*, choose an eligible target (options are ordered by a transparent recommendation score), check or override the automatically detected task (classification or regression), and optionally choose a positive class for binary classification. Leave it off for a statistics-only report.
- Recent reports are stored locally; use **Open report**, the PDF icon, or the trash icon to remove a report.

### Report view

![Lumen report view](docs/screenshots/report-top.png)

The report is organised into:

1. **Executive summary** — narrative overview, headline finding, four key metrics.
2. **Analysis plan** — planner chips, focus, selected analyses, cleaning log, warnings, and a collapsible "working papers" area with column roles and data notes.
3. **Findings** — cards for tests that survived FDR correction.
4. **Figures** — chart cards with captions and a click-to-zoom lightbox.
5. **Statistical tests** — one card per test with summary, test statistic, p-value, FDR q-value, effect size, assumption checks, sensitivity analysis, post-hoc comparisons and the model's rationale.
6. **Model** — when a predictive model was trained: task/target/best model, four headline metrics, a **Try the model** panel for entering feature values and seeing a prediction, **All evaluation metrics** (additional performance, probability and error statistics, training vs held-out), per-class results, **Cross-validation fold scores**, how the winner was chosen, leaderboard, ROC (or predicted-vs-actual) and other figures, model notes, and downloads for the standalone model report and joblib artifact. On a report without a model, this section offers a **Train predictive model** form so you can add one later without re-uploading the file.
7. **Data & descriptives** — numeric, categorical and date summaries plus a full data dictionary.
8. **Method & limitations** — caveats and suggested next steps.

More views: [plan details](docs/screenshots/report-plan-details.png) · [findings](docs/screenshots/report-findings.png) · [figures](docs/screenshots/report-figures.png) · [tests](docs/screenshots/report-tests.png) · [descriptives](docs/screenshots/report-data.png) · [method](docs/screenshots/report-method.png) · [Iris XLSX report](docs/screenshots/iris-top.png) · [mobile report](docs/screenshots/report-mobile-top.png).

Predictive-modelling views: [home model setup](docs/screenshots/home-ml-setup.png) · [classification model report](docs/screenshots/report-model-classification.png) · [all evaluation metrics and CV folds](docs/screenshots/report-model-metrics.png) · [try a classification model](docs/screenshots/report-model-try.png) · [try a regression model](docs/screenshots/report-model-try-regression.png) · [model figures](docs/screenshots/report-model-charts.png) · [regression model report](docs/screenshots/report-model-regression.png) · [add a model to an existing report](docs/screenshots/report-model-add.png).

### PDF

Use **Download PDF** in the masthead or sticky navigation. Example outputs generated by this build:

- [Cardiology pilot — sample PDF](docs/sample-report-cardiology.pdf) (14 pages)
- [Iris morphometrics — sample PDF](docs/sample-report-iris.pdf) (11 pages)
- [Iris classification — full report with model section](docs/sample-report-iris-classification.pdf) (16 pages) and its [standalone Model Performance Report](docs/sample-model-report-iris-classification.pdf) (7 pages)
- [Cardiology systolic BP regression — full report with model section](docs/sample-report-cardiology-regression.pdf) (20 pages) and its [standalone Model Performance Report](docs/sample-model-report-cardiology-regression.pdf) (8 pages)
- [Cardiology adverse-event classification — full report with model section](docs/sample-report-cardiology-classification.pdf) (20 pages) and its [standalone Model Performance Report](docs/sample-model-report-cardiology-classification.pdf) (8 pages)

The main PDF mirrors the web report: cover, executive summary, analysis plan and cleaning, findings, test cards with assumptions, all figures, descriptive tables, an optional predictive-modelling section with leaderboard and model figures, methodology, and appendix data dictionary. It is generated locally with ReportLab; no browser or external conversion service is needed. The standalone **Model Performance Report PDF** focuses only on the ML workflow and is available from the Model section.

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
optional: ML workflow
   ├─ preview_dataset() / target capabilities ── task + eligibility checks
   ├─ Qwen3.5 2B ML planner ── task, positive class, 5–8 model shortlist
   ├─ prepare_ml_data() ── clean target rows, exclude unusable predictors
   ├─ compare pipelines ── impute/scale/one-hot + 5–8 classifiers or regressors,
   │                       CV ROC AUC (classification) / CV R² (regression)
   ├─ held-out evaluation ── accuracy, ROC AUC, F1, R², RMSE, MAE, ROC, confusion…
   └─ artifacts ── best_model.joblib + model_report.pdf
   │
   ▼
generate_pdf() ── ReportLab main report (+ model section); generate_model_pdf()
   │
   ▼
report.json + charts/ + report.pdf + model_report.pdf + models/ + source copy in data/reports/<id>/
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

## Predictive modelling (optional)

Lumen can treat the cleaned table as a supervised tabular machine-learning problem. The user chooses **whether** to train a model, **which column** is the target, and optionally the task and positive class. The local model classifies the task when set to auto and selects a diverse shortlist of algorithms; all preprocessing, fitting, selection and evaluation are deterministic and run locally with scikit-learn (plus optional XGBoost and LightGBM).

### Target and task detection

- A target must be usable as a prediction outcome. Record identifiers, constants, mostly-missing fields (≥50%), free text and date/time fields are rejected.
- **Classification** is available when the target is categorical/boolean with 2–12 classes and at least 3 examples per class, or an integer-coded numeric column with 2–12 classes and enough examples per class.
- **Regression** is available when the target is numeric with at least 8 distinct values and non-zero variance.
- An integer-coded target with 8–12 distinct values can support both tasks. For example, `adverse_event` is classification-only, `systolic_bp` is regression-only, and `follow_up_weeks` (8–16) can be used either way. The preview API and UI return `eligible_tasks` per column.
- **Target suggestions** are ordered by a transparent, explainable heuristic rather than a hidden model. Outcome-like names score highest (with token matching and fuzzy matching for slightly mangled headers such as `2urvived` → `survived`), known design/feature names are de-prioritised, and column position is only a small tie-break. All eligible columns remain selectable. For example, the latest version recommends `2urvived` over `Pclass`, `Habitat` over `Skeleton` in the Evolution data, and keeps `class` ahead of `habitat` in the mushroom data.
- **Auto** task mode: Qwen3.5 2B receives target capabilities, class counts and eligible task options, and chooses classification or regression with a reason. If the local model is unavailable or returns an incompatible task, Lumen falls back to the deterministic target-type inference and labels the source honestly (`Local model`, `Rules (heuristic)`, or `Your choice`). A manual user choice always wins; an incompatible manual choice (e.g. regression on a categorical target) returns a clear 400 error rather than silently changing the task.
- **Positive class** is used only for binary classification. The user can choose it; otherwise the local model proposes the meaningful event class when clear, falling back to the minority class. For multiclass targets, metrics are macro/weighted averages and there is no single positive class.

### Algorithms available

The model menu contains common, well-understood tabular algorithms. The planner selects 5–8 of the applicable algorithms; the engine validates the shortlist and fills gaps with rule-based choices (and at least five models are compared whenever at least five are available).

| Family | Classification | Regression |
|---|---|---|
| Linear / regularised linear | Logistic Regression, Linear Discriminant Analysis | Linear Regression, Ridge, Lasso, Elastic Net |
| Tree ensembles | Random Forest, Extra Trees | Random Forest, Extra Trees |
| Gradient boosting | Histogram Gradient Boosting, Gradient Boosting, XGBoost, LightGBM | Histogram Gradient Boosting, Gradient Boosting, XGBoost, LightGBM |
| Kernel methods | Support Vector Machine (RBF, probability-calibrated) | Support Vector Regression (RBF) |
| Instance-based | K-Nearest Neighbours | K-Nearest Neighbours |
| Probabilistic / neural | Gaussian Naive Bayes, MLP neural network | MLP neural network |

That is 12 classifiers and 13 regressors across 17 distinct algorithm identifiers. XGBoost and LightGBM are used when their packages import successfully; the engine also works without them. To keep comparisons responsive, SVC/SVR/MLP are skipped above 6,000 rows (MLP also needs at least 80 rows), and the whole modelling table is capped at **20,000 rows** (a stratified/random sample is used with a note if larger). Up to 12 target classes and a minimum of 30 eligible rows apply.

### Workflow

1. **Preview / options** — the same clean preparation plus target-capability checks produces eligible targets, their recommended order and target/task suggestions. Old reports can request options via `/api/reports/{id}/ml-options`.
2. **ML planning** — Qwen3.5 2B receives a compact profile of the target, row count, class counts and the model catalog. It returns a JSON plan with `task`, `positive_class`, `task_reason`, 5–8 `models`, and a short rationale. Schema-constrained output plus the deterministic validator prevents invented model IDs; model counts are topped up transparently if needed. Every report records whether the task and shortlist came from the local model, the user, rules, or a mix.
3. **Feature preparation** — the target is removed from the predictors. Identifiers, constants, ≥50%-missing columns, date/time fields, free text and high-cardinality categoricals (>30 levels) are excluded and listed in the report. Before scikit-learn sees the data, numeric predictors are converted to plain `float64` with `NaN` and categorical predictors to plain strings with `NaN`; this removes pandas 3 nullable-dtype `pd.NA` values that break missing-value masks. Columns that become completely empty after target filtering are also removed and disclosed. Numeric predictors are median-imputed and standardised; categorical predictors are most-frequent-imputed and one-hot encoded (`handle_unknown="ignore"`, rare categories grouped up to 30). Rows with a missing target are dropped and counted. This version does not engineer date features or detect target leakage automatically; exclude predictors that would not be available at prediction time.
4. **Split** — an 80/20 train/test split (random seed 42). Classification uses a stratified split, with the test fraction increased up to 40% for small multiclass targets so every class can be represented. The test set never influences which model wins: selection uses cross-validation scores only; held-out metrics are reported for the winner and, for transparency, for every candidate in the leaderboard.
5. **Model comparison** — each candidate is a full scikit-learn `Pipeline` (preprocessing + estimator), trained only on the training split. Cross-validation uses stratified folds for classification and ordinary folds for regression: up to 5 folds, reduced when class counts are small. Primary selection score: **ROC AUC** for binary classification, **one-vs-rest macro ROC AUC** for multiclass, and **R²** for regression. Fold-by-fold scores, mean and SD are stored and shown in the web report. Every candidate is also evaluated on the test set for the leaderboard, but the winner is the highest mean CV score only. If a planned candidate fails to fit, Lumen automatically tries backup models from the same validated catalog until the planned number of successful comparisons is reached; failure reasons are retained and logged.
6. **Held-out evaluation** — the winning fitted pipeline is scored on the test set:
   - Classification: accuracy, balanced accuracy, precision, recall, F1, ROC AUC (positive class for binary; macro OvR for multiclass), average precision / PR AUC, log loss, Brier score (binary), specificity and negative predictive value (binary), Matthews correlation coefficient, Cohen's kappa, macro/weighted variants, per-class metrics, confusion matrix, and ROC curves.
   - Regression: R², RMSE, MAE, MAPE (when non-zero targets permit), median absolute error, maximum error, explained variance, target/residual means and standard deviations, residual 5th/95th percentiles, predicted-vs-actual scatter, and residual plot.
   - The fitted winner is also scored on its training split and shown alongside the held-out result, so the train-vs-test gap is visible.
7. **Interpretation** — permutation importance is computed on the held-out test set (top 10 shown; original feature names; primary scoring metric), alongside deterministic caveats about causal inference, single-split variance and external validation. An **All evaluation metrics** panel and a **Cross-validation fold scores** panel expose the complete numbers in the web report; the PDFs include a training-vs-held-out **Evaluation detail** table.
8. **Artifacts** — the winning pipeline and metadata are saved as `models/best_model.joblib`; charts as `charts/ml_*.png`; the standalone `model_report.pdf` and the main-with-model-section `report.pdf` are generated. A report created without ML can gain (or replace) its model later through `POST /api/reports/{id}/model`, which reconstructs the cleaned table from the stored source and cleaning flags.

### Trying a trained model

Every report with a trained model has a **Try the model** panel in its Model section, and the model summary has a matching button. The panel runs the saved pipeline on one hypothetical record — it does not retrain or change the model.

![Try the model with a classification prediction](docs/screenshots/report-model-try.png)

- Numeric features appear as editable fields and categorical features as selectors limited to levels seen in the modelling table. Defaults are the median and most common level in the eligible data.
- Models with 12 or fewer features show the inputs expanded; wider tables tuck them into a **Feature inputs** expander. The **Try the model** button in the summary opens the form, scrolls to it and focuses the first field.
- Leave any field blank to let the pipeline's learned imputation fill it; the result lists which fields were imputed. Numeric values outside the observed range are accepted but flagged as extrapolation.
- **Classification** returns the predicted class and, when the pipeline exposes probabilities, the full class-probability distribution. For binary tasks the chosen positive class is marked. **Regression** returns a point estimate plus the observed target range, median and eligible-record count.
- Inputs go only to the local service, are not written into the report and are not used to tune or retrain the model. Invalid numbers or category levels return a clear error and leave the report unchanged.
- The output is a model estimate, not a cause, guarantee, prediction interval or per-record explanation. Global permutation importance remains available in the model figures and details.

Trying a regression model shows a numeric estimate and the context of the target values:

![Try the model with a regression prediction](docs/screenshots/report-model-try-regression.png)

### What the model performance report contains

- **Web Model section / main PDF section**: best model and family, task, target, positive class, task/shortlist sources, local planner latency, headline + summary, four metric cards, an interactive **Try the model** panel and **All evaluation metrics** detail (web only), **Cross-validation fold scores** (web only), selection methodology, leaderboard, a training-vs-held-out **Evaluation detail** table in the PDF, caveats, model notes, excluded predictors, model figures, and download actions.
- **Standalone Model Performance Report PDF**: navy cover with target/task/best model and headline metrics, model-at-a-glance, approach and leaderboard, a training-vs-held-out **Evaluation detail** table, all diagnostic figures, interpretation/caveats, feature importance, excluded columns, and a model card.
- **Figures**: model comparison (CV mean ± SD with held-out test score as diamonds); ROC curves (binary or one-vs-rest with per-class AUC) and confusion matrix for classification; predicted-vs-actual and residuals for regression; permutation-importance chart in both tasks.
- **Downloads**: standalone model report PDF (`/api/reports/{id}/model-report.pdf`) and the fitted joblib pipeline (`/api/reports/{id}/model.joblib`). Only load a joblib/pickle artifact from a trusted source.

Example real runs on this machine (Qwen3.5 2B selected the models and task with no fallback on these runs):

| Run | Models compared | Winner (selected by CV) | Held-out test result |
|---|---|---|---|
| Iris → `species` (3 classes) | Logistic Regression, Random Forest, Extra Trees, XGBoost, Histogram Gradient Boosting | Logistic Regression (CV ROC AUC 1.000 ± 0.000) | 24 records: accuracy 100%, ROC AUC 1.000, F1 1.000 (synthetic, easy data) |
| Cardiology → `systolic_bp` (regression) | Ridge, Linear Regression, Random Forest, Extra Trees, Histogram Gradient Boosting | Ridge (CV R² 0.324 ± 0.219) | 36 records: R² 0.480, RMSE 9.48, MAE 7.57, MAPE 5.49% |
| Cardiology → `adverse_event` (binary) | Random Forest, XGBoost, Histogram Gradient Boosting, Extra Trees, Logistic Regression | Random Forest (CV ROC AUC 0.627 ± 0.089) | 36 records: accuracy 80.6%, ROC AUC 0.289, F1 0.000 for `Yes` — a useful warning about small, imbalanced splits |
| Penguins LTER → `Species` (3 classes) | Extra Trees, Logistic Regression, Histogram Gradient Boosting, Random Forest, XGBoost | Extra Trees (CV ROC AUC 1.000 ± 0.000) | 69 records: accuracy 100%, ROC AUC 1.000, F1 1.000 |
| UCI Heart Disease → `num` (5 classes) | Logistic Regression, Random Forest, XGBoost, Histogram Gradient Boosting, Extra Trees | Logistic Regression (CV ROC AUC 0.801 ± 0.018) | 184 records: accuracy 58.7%, ROC AUC 0.833, macro F1 0.313, MCC 0.386 |

The `adverse_event` row is deliberately included: cross-validation can look acceptable while a single small test split performs poorly. Lumen reports both and does not hide the held-out result. The Penguins and UCI Heart Disease runs at the end are the datasets that previously failed with the generic "None of the candidate models..." message; both now run successfully. ML planning latency was roughly 8–20 s for these runs; generation with ML enabled took roughly one to three minutes for small/medium datasets (83–187 s across runs in this session). Tables that reach the 20,000-row modelling cap can take several minutes because candidate models are cross-validated; the UI keeps the analysis running with staged status messages and an elapsed timer.

Using the downloaded artifact:

```python
import joblib
import pandas as pd

bundle = joblib.load("best_model.joblib")          # trusted files only
pipe = bundle["pipeline"]
X_new = pd.DataFrame([...], columns=bundle["feature_columns"])
pred = pipe.predict(X_new)
```

The bundle also stores the target, task, class list, positive class and feature metadata. The pipeline includes all imputers, scaling and one-hot encoding, so the same transformations are applied at prediction time.

## API

The FastAPI app is self-documenting via the code in [`app/main.py`](app/main.py); interactive docs are intentionally disabled. All endpoints are same-origin JSON unless noted.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | App and Ollama/model readiness |
| GET | `/api/samples` | Built-in sample dataset catalogue |
| POST | `/api/preview` | Multipart upload: `file` (required), `sheet` (optional) → ML target/task options |
| GET | `/api/samples/{key}/preview` | Target/task options for a built-in sample |
| POST | `/api/reports` | Multipart upload: `file`, optional `sheet`, `ml_enabled`, `ml_target`, `ml_task`, `ml_positive_class` → report JSON |
| POST | `/api/samples/{key}/reports` | Generate from a sample; optional JSON body with the same ML options |
| GET | `/api/reports` | Recent report summaries |
| GET | `/api/reports/{id}` | Full report JSON |
| POST | `/api/reports/{id}/model` | Train/replace a model: JSON `{target, task?, positive_class?}` → updated report JSON |
| GET | `/api/reports/{id}/ml-options` | Target/task options for an existing report (also needed for older reports) |
| GET | `/api/reports/{id}/model/inputs` | Feature schema for trying the model: fields, defaults, options and target context |
| POST | `/api/reports/{id}/model/predict` | Predict from one record: JSON `{values: {feature: value, ...}}` → class/probabilities or numeric value, warnings |
| GET | `/api/reports/{id}/model-report.pdf` | Download the standalone Model Performance Report PDF |
| GET | `/api/reports/{id}/model.joblib` | Download the fitted pipeline + metadata |
| DELETE | `/api/reports/{id}` | Remove a local report folder |
| GET | `/api/reports/{id}/pdf` | Download the generated PDF |
| GET | `/api/reports/{id}/charts/{file}` | Generated chart PNG (statistical `chart_*` and model `ml_*`) |

Example:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/reports `
  -F "file=@samples\cardiology_pilot.csv"

curl.exe -X POST http://127.0.0.1:8000/api/reports `
  -F "file=@samples\iris_measurements.xlsx" `
  -F "sheet=Iris measurements"

# Same upload, with a classification model on species
curl.exe -X POST http://127.0.0.1:8000/api/reports `
  -F "file=@samples\iris_measurements.xlsx" `
  -F "ml_enabled=true" -F "ml_target=species" -F "ml_task=auto"

# Sample + regression model via JSON body
curl.exe -X POST http://127.0.0.1:8000/api/samples/cardiology/reports `
  -H "Content-Type: application/json" `
  -d "{\"ml_enabled\":true,\"ml_target\":\"systolic_bp\",\"ml_task\":\"auto\"}"

# Add a model to an existing report (report id from the library)
curl.exe -X POST http://127.0.0.1:8000/api/reports/REPLACE_WITH_REPORT_ID/model `
  -H "Content-Type: application/json" `
  -d "{\"target\":\"systolic_bp\",\"task\":\"auto\"}"
```

Try a saved model through the API. The inputs endpoint supplies the exact field names, kinds and defaults; missing feature keys are treated as blank and imputed by the pipeline.

```python
import requests

base = "http://127.0.0.1:8000"
report_id = "REPLACE_WITH_REPORT_ID"
schema = requests.get(f"{base}/api/reports/{report_id}/model/inputs").json()
values = {field["name"]: field.get("default") for field in schema["features"]}
result = requests.post(
    f"{base}/api/reports/{report_id}/model/predict", json={"values": values}
).json()

print(result["prediction"])
print(result.get("probabilities"))   # classification only
print(result["warnings"])            # imputed fields or extrapolation
```

Errors return `{"detail":"..."}` with 400 (bad/unsupported data or invalid target/task), 404 (missing report/artifact), 413 (over 250 MB), or 422 (malformed request). Uploads are capped at 250 MB and analysis at 1,000,000 rows (the first 1,000,000 are used with a warning). For an incompatible task, the detail explains why the target cannot be used that way. If every candidate model fails, the 400 detail includes representative per-model reasons and notes whether backup candidates were tried, instead of only a generic hint.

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
│  ├─ ml_engine.py     target capabilities, model catalog, preprocessing, CV & test evaluation
│  ├─ ml_planner.py    Ollama ML workflow planner (task, positive class, model shortlist)
│  ├─ ml_charts.py     ROC, confusion, comparison, predicted-vs-actual, residual, importance figures
│  ├─ ml_pdf.py        standalone Model Performance Report PDF
│  ├─ samples.py       synthetic bundled datasets
│  ├─ service.py       end-to-end orchestration, add-model flow, try-model predictions, PDF regeneration
│  ├─ storage.py       filesystem persistence
│  └─ main.py          FastAPI routes and static serving
├─ web/                self-contained HTML/CSS/JS frontend + fonts
├─ samples/            cardiology_pilot.csv, iris_measurements.xlsx
├─ scripts/            make_samples.py, smoke_test.py, evaluate_planner.py, evaluate_ml.py
├─ tests/              pytest suite (18 tests: test_core.py + test_ml.py)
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
# 18 unit/integration tests, with fake planners (no Ollama needed; ML tests train real pipelines):
.\.venv\Scripts\python.exe -m pytest tests -q

# Real end-to-end smoke test on both samples (uses Ollama; prints a summary and deletes its reports):
.\.venv\Scripts\python.exe scripts\smoke_test.py

# Force the rules-only path to check that fallback still works:
.\.venv\Scripts\python.exe scripts\smoke_test.py --fallback

# Inspect the live planner's choices, validation notes and tests without keeping reports:
.\.venv\Scripts\python.exe scripts\evaluate_planner.py

# Real ML workflow check on Iris classification and Cardiology regression (uses Ollama; removes its reports):
.\.venv\Scripts\python.exe scripts\evaluate_ml.py
```

What was verified on this machine:

- Core pytest suite (`test_core.py`, 9 tests): cleaning, rule fallback, fixed-slot statistical plan validation, legacy plan validation, FDR vs `statsmodels`, Welch p-value vs SciPy, chart-spec coverage, JSON serialisability, full sample reports with PDF parsing, XLSX workbook round-trip/analysis, CSV encoding/delimiter handling with the C parser, and unlimited report-library listing.
- ML pytest suite (`test_ml.py`, 9 tests): preview/target capabilities, target ranking, task/manual-override rules, classification training with leaderboard/CV selection/ROC/confusion/importance/artifact, regression training with predicted-vs-actual/residuals/metrics/artifact, pandas-3 nullable string/numeric features with missing values, training the winner's training-split metrics, backup-candidate fallback, all-candidate failure diagnostics, PDF report generation, model replacement on an existing report, try-model input schemas and predictions for both tasks, imputation/extrapolation warnings, invalid-input errors, and clean errors for incompatible targets/tasks. **18 passed in total.**
- Live server against the real Qwen3.5 2B model: statistical-only reports, classification at creation (Iris → species), regression at creation (Cardiology → systolic BP), adding a model after report creation, and new reports on the previously failing Penguins LTER and UCI Heart Disease datasets; standalone model reports and main PDFs were generated and parsed. Real showcase metrics are listed above.
- Real ML report results: Iris Logistic Regression test accuracy 100%, ROC AUC 1.000 on 24 held-out records; Cardiology systolic BP Ridge R² 0.480, RMSE 9.48, MAE 7.57 on 36 held-out records; Cardiology adverse-event Random Forest CV ROC AUC 0.627 vs held-out ROC AUC 0.289 (shown honestly). Real target-suggestion checks: Penguins → `Species`, UCI Heart → `num`, Titanic-derived → `2urvived`, Evolution → `Habitat`, mushrooms → `class`.
- Large-data checks on this machine: a 1,000,100-row × 8-column synthetic CSV (43 MB) was parsed and truncated to 1,000,000 rows in about 2 s; preview took about 26 s; a 20,000-row, 5-model comparison (Logistic Regression, Random Forest, Histogram Gradient Boosting, XGBoost, KNN) finished in about 38 s before PDF composition. A full 1,000,000-row report with ML enabled (20,000 modelled rows, 8 candidates, rules-fallback planning, charts and both PDFs) completed in about 144 s. Exact times vary with hardware, selected models and table width.
- API checks: health, preview for samples and uploads, ML generation at creation, add-model endpoint, ml-options endpoint, model inputs and predictions for classification and regression, positive-class probabilities, blank-field imputation, extrapolation warnings, invalid numeric/category values, unknown fields, no-model and unknown-report errors, PDF and joblib downloads, report summaries with ML metadata, error cases (bad extension, empty/header-only files, invalid target/task), chart delivery, delete/cleanup.
- Report library check: `/api/reports` reports the real total and returns up to 100 newest reports by default. This fixed an older UI/API cap of 18 that made the oldest report appear to disappear once more reports were added; all local reports are now listed.
- Headless Edge review of home (ML setup via file and sample, ML-off and ML-on flows), target ordering for the problematic datasets, a no-model report with training form, ML reports (classification and regression), add-model flow, new **All evaluation metrics** / **Cross-validation fold scores** details, training-vs-held-out PDF tables, the **Try the model** panel on classification, regression and binary models (prediction, probability breakdown, blank-field and invalid-input handling, reset, keyboard focus), chart lightbox, and 390/360 px layouts with no page-level horizontal overflow. The UI is self-contained: no CDN/JS libraries; fonts are OFL self-hosted files.
- PDFs visually reviewed with rendered page images: main report with ML section and standalone Model Performance Report for classification and regression, including the new Evaluation detail table.

Things not covered: real OS drag-and-drop/file-picker automation, Firefox/Safari rendering, network drop mid-analysis, model calibration/threshold optimization, per-record prediction explanations, a full 250 MB upload or Excel workbook at the row limit, and complex spreadsheet layouts (see limitations).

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
- **Predictive models** are trained automatically with sensible defaults, not tuned by an expert. Hyperparameters are fixed per algorithm; there is no nested hyperparameter search, probability calibration, decision-threshold optimization, or fairness/bias audit. Metrics from a single random split are noisy, especially for small or imbalanced targets. Use the Model Performance Report as an internal baseline and validate on independent data before deployment.
- **Try the model** is a what-if point calculator for one record. It does not produce prediction intervals, per-record explanations or counterfactual advice, and its probabilities are only as trustworthy as the saved pipeline's validation. Numeric inputs outside the observed range are allowed with a warning rather than blocked; treat those predictions as extrapolations.
- The ML workflow selects the winner by cross-validation only, but held-out test metrics are also displayed for every candidate in the leaderboard for transparency. Do not pick a different model solely because it happens to look better on the test column; that would make the test set part of selection.
- The ML feature excludes identifiers, constants, ≥50%-missing fields, date/time fields, free text and >30-level categorical predictors. It does not automatically detect target leakage: remove any feature that would not be known at prediction time (for example, a treatment or follow-up field recorded after the outcome). 
- ML limits: at least 30 rows; up to 12 target classes with at least 3 examples per class; up to 20,000 rows modelled (a representative sample is drawn above this); SVC/SVR/MLP are skipped above 6,000 rows; 5–8 algorithms are compared per run. Date feature engineering, text modelling, image data, survival/ordinal regression, and multi-label classification are out of scope.
- The downloaded joblib artifact contains a pickled scikit-learn pipeline. Joblib/pickle files can execute code on load; only load artifacts from sources you trust.
- It targets ordinary rectangular tables: a single header row followed by observations. Merged cells, multi-row headers, multi-table sheets, heavy spreadsheet formatting, and exotic file layouts are out of scope. Only one sheet is analysed per report (first sheet, or the named sheet).
- Plans are automated. A 2B model can misclassify a column's semantic role, choose a less useful outcome, or omit a comparison; the schema and deterministic validator guarantee *structural* validity, not subject-matter judgement. The reviewable plan, assumption flags and fallback disclosures are there so a person can check the reasoning.
- On some runs the model leaves a slot unfilled or repeats a grouping factor. Lumen then completes up to two group, one association and two correlation slots with clearly labelled rules-based choices. Reports with this mixed mode show **Partial rules fallback**.
- FDR correction applies to the planned, successfully computed tests. It does not cover unplanned or post-hoc comparisons beyond the Holm adjustment shown within significant omnibus tests.
- Larger tables (above 1,000,000 rows) are analysed on the first 1,000,000 with a warning; uploads above 250 MB are rejected. CSV/TSV files are decoded from a 2 MB sample before parsing with pandas' C engine; very large Excel workbooks still need to be fully parsed before truncation, so CSV is the better format for large inputs.
- Charts are static PNGs from matplotlib; there is no in-browser interactive chart editing or data-row browser. The UI has been verified in Chromium-based Edge; other modern browsers should work but were not run here.
- The bundled datasets are synthetic demonstration data, not real patient/biological records.

## Privacy & local data

- Uploaded files, charts, report JSON, PDFs, the optional fitted model (`models/best_model.joblib`) and model reports are written only under `data/reports/<id>/` on this machine.
- Values entered in **Try the model** are sent only to the local service to produce that one prediction; they are not saved in the report, model artifact or application logs.
- The only network call in the application is to your configured local Ollama endpoint; the frontend loads no remote fonts, scripts or analytics, and makes no outbound requests.
- The model receives a summary profile, not raw rows. (For very small tables, a few example values can appear in the profile's categorical samples; raw rows are never sent anywhere off the machine.)
- Deleting a report through the UI removes its local folder. The app never sends data to an external service.

## Credits

- **UI fonts:** Fraunces and Manrope, self-hosted under the SIL Open Font License (license files in [`web/fonts/`](web/fonts)).
- **PDF fonts:** Segoe UI and Georgia from the local Windows installation, with built-in PDF-font fallbacks.
- **Stack:** FastAPI, Uvicorn, pandas, NumPy, SciPy, scikit-learn, joblib, XGBoost, LightGBM, matplotlib, ReportLab, openpyxl, xlrd, pypdf, Pillow, Ollama/Qwen.

*Lumen is an automated analysis assistant. Read the methodology, caveats and assumption checks before acting on a finding.*
