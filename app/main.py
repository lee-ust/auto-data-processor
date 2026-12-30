"""FastAPI application for Lumen."""

from __future__ import annotations

import functools
import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from . import __version__
from .config import (
    ALLOWED_EXTENSIONS,
    APP_NAME,
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_MB,
    MAX_ROWS,
    REPORTS_DIR,
    WEB_DIR,
)
from .ingest import DataError
from .llm import ollama_status
from .ml_engine import MLDataError, MODEL_SPECS
from .samples import SAMPLES, ensure_samples, sample_catalog
from .service import (
    add_model_to_report,
    build_report,
    build_sample_report,
    get_ml_options,
    get_model_inputs,
    normalize_ml_config,
    predict_with_model,
    preview_from_bytes,
    preview_sample,
)
from .storage import (
    ReportNotFound,
    delete_report,
    list_reports,
    load_report,
    report_dir,
    safe_pdf_name,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(name)s  %(message)s",
)
logger = logging.getLogger("lumen")


class SampleReportOptions(BaseModel):
    ml_enabled: bool = False
    ml_target: str | None = None
    ml_task: str = "auto"
    ml_positive_class: str | None = None


class ModelRequest(BaseModel):
    target: str
    task: str = "auto"
    positive_class: str | None = None


class PredictionRequest(BaseModel):
    values: dict[str, str | int | float | bool | None]


_SAFE_DOWNLOAD_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _download_name(name: str | None, fallback: str) -> str:
    cleaned = _SAFE_DOWNLOAD_RE.sub("_", str(name or "")).strip("._")
    return cleaned[:120] or fallback


async def _read_upload_limited(upload: UploadFile) -> tuple[str, bytes]:
    filename = Path(upload.filename or "upload").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise DataError("Unsupported file type. Upload a .csv, .tsv, .xlsx, or .xls file.")
    chunks = bytearray()
    while True:
        chunk = await upload.read(2 * 1024 * 1024)
        if not chunk:
            break
        chunks.extend(chunk)
        if len(chunks) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail=f"The file is larger than the {MAX_UPLOAD_MB} MB upload limit.")
    await upload.close()
    if not chunks:
        raise DataError("The uploaded file is empty.")
    return filename, bytes(chunks)


@asynccontextmanager
async def lifespan(_: FastAPI):
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ensure_samples()
    logger.info("Lumen is ready at http://127.0.0.1:8000  (web UI: %s)", WEB_DIR)
    yield


app = FastAPI(
    title=APP_NAME,
    version=__version__,
    description="Local, AI-assisted statistical reports from CSV and Excel data.",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


@app.exception_handler(DataError)
async def data_error_handler(_: Request, exc: DataError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(MLDataError)
async def ml_data_error_handler(_: Request, exc: MLDataError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(ReportNotFound)
async def report_not_found_handler(_: Request, exc: ReportNotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": "The request was missing required fields or used an unsupported format."},
    )


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index():
    path = WEB_DIR / "index.html"
    if not path.exists():
        raise HTTPException(status_code=503, detail="The web interface has not been built yet.")
    return FileResponse(path, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    icon = WEB_DIR / "favicon.svg"
    if icon.exists():
        return FileResponse(icon, media_type="image/svg+xml")
    raise HTTPException(status_code=404, detail="Not found")


@app.get("/api/health")
async def health():
    ollama = ollama_status()
    algorithm_count = len({mid for task in ("classification", "regression") for mid in MODEL_SPECS[task]})
    return {
        "status": "ok",
        "name": APP_NAME,
        "version": __version__,
        "ollama": ollama,
        "max_upload_mb": MAX_UPLOAD_MB,
        "max_rows": MAX_ROWS,
        "accepted_extensions": sorted(ALLOWED_EXTENSIONS),
        "ml": {
            "available": True,
            "tasks": ["classification", "regression"],
            "algorithm_count": algorithm_count,
        },
    }


@app.get("/api/samples")
async def samples():
    return {"samples": sample_catalog()}


@app.post("/api/preview")
async def preview_upload(
    file: UploadFile = File(...),
    sheet: str | None = Form(default=None),
):
    """Inspect a file and return target options before committing to a report."""
    filename, data = await _read_upload_limited(file)
    sheet_value = sheet.strip() if isinstance(sheet, str) and sheet.strip() else None
    logger.info("Previewing upload %s (%d bytes)", filename, len(data))
    return await run_in_threadpool(functools.partial(preview_from_bytes, data, filename, sheet=sheet_value))


@app.get("/api/samples/{sample_key}/preview")
async def preview_sample_dataset(sample_key: str):
    if sample_key not in SAMPLES:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    return await run_in_threadpool(preview_sample, sample_key)


@app.post("/api/reports")
async def create_report(
    file: UploadFile = File(...),
    sheet: str | None = Form(default=None),
    ml_enabled: str | None = Form(default=None),
    ml_target: str | None = Form(default=None),
    ml_task: str | None = Form(default=None),
    ml_positive_class: str | None = Form(default=None),
):
    filename, data = await _read_upload_limited(file)
    sheet_value = sheet.strip() if isinstance(sheet, str) and sheet.strip() else None
    ml_config = normalize_ml_config(
        ml_enabled=ml_enabled,
        ml_target=ml_target,
        ml_task=ml_task,
        ml_positive_class=ml_positive_class,
    )
    logger.info(
        "Analysing upload %s (%d bytes), ml=%s",
        filename,
        len(data),
        (ml_config or {}).get("target") if ml_config else "off",
    )
    report = await run_in_threadpool(
        functools.partial(build_report, data, filename, sheet=sheet_value, ml_config=ml_config)
    )
    logger.info(
        "Report %s ready: %s tests, %s significant; planner=%s; ml=%s",
        report["id"],
        report["significance"]["n_tests"],
        report["significance"]["n_significant"],
        report["model"]["source"],
        (report.get("ml") or {}).get("best_model", {}).get("name", "off"),
    )
    return report


@app.post("/api/samples/{sample_key}/reports")
async def create_sample_report(
    sample_key: str,
    options: SampleReportOptions | None = Body(default=None),
):
    if sample_key not in SAMPLES:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    opts = options or SampleReportOptions()
    ml_config = normalize_ml_config(
        ml_enabled=opts.ml_enabled,
        ml_target=opts.ml_target,
        ml_task=opts.ml_task,
        ml_positive_class=opts.ml_positive_class,
    )
    logger.info(
        "Analysing sample %s, ml=%s",
        sample_key,
        (ml_config or {}).get("target") if ml_config else "off",
    )
    report = await run_in_threadpool(functools.partial(build_sample_report, sample_key, ml_config=ml_config))
    logger.info(
        "Sample report %s ready: %s tests, %s significant; planner=%s; ml=%s",
        report["id"],
        report["significance"]["n_tests"],
        report["significance"]["n_significant"],
        report["model"]["source"],
        (report.get("ml") or {}).get("best_model", {}).get("name", "off"),
    )
    return report


@app.get("/api/reports")
async def reports_index(limit: int = 100):
    items = list_reports(limit=None)
    safe_limit = max(1, min(int(limit), 500))
    return {"reports": items[:safe_limit], "total": len(items)}


@app.get("/api/reports/{report_id}")
async def get_report(report_id: str):
    return load_report(report_id)


@app.get("/api/reports/{report_id}/ml-options")
async def report_ml_options(report_id: str):
    return await run_in_threadpool(get_ml_options, report_id)


@app.post("/api/reports/{report_id}/model")
async def train_report_model(report_id: str, body: ModelRequest):
    logger.info("Training predictive model for report %s: target=%r task=%r", report_id, body.target, body.task)
    report = await run_in_threadpool(
        functools.partial(
            add_model_to_report,
            report_id,
            target=body.target,
            task=body.task,
            positive_class=body.positive_class,
        )
    )
    logger.info(
        "Model ready for report %s: %s (%s; %s)",
        report_id,
        (report.get("ml") or {}).get("target"),
        (report.get("ml") or {}).get("task"),
        (report.get("ml") or {}).get("best_model", {}).get("name"),
    )
    return report


@app.get("/api/reports/{report_id}/model/inputs")
async def report_model_inputs(report_id: str):
    return await run_in_threadpool(get_model_inputs, report_id)


@app.post("/api/reports/{report_id}/model/predict")
async def predict_report_model(report_id: str, body: PredictionRequest):
    return await run_in_threadpool(predict_with_model, report_id, body.values)


@app.delete("/api/reports/{report_id}")
async def remove_report(report_id: str):
    removed = delete_report(report_id)
    if not removed:
        raise ReportNotFound("Report not found.")
    return {"deleted": True, "id": report_id}


@app.get("/api/reports/{report_id}/pdf")
async def get_pdf(report_id: str):
    report = load_report(report_id)
    path = report_dir(report_id) / "report.pdf"
    if not report.get("pdf_available") or not path.exists():
        raise HTTPException(
            status_code=404,
            detail="A PDF is not available for this report. You can regenerate the report from the uploaded file.",
        )
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=safe_pdf_name(report),
        headers={"Cache-Control": "private, max-age=0, must-revalidate"},
    )


@app.get("/api/reports/{report_id}/model-report.pdf")
async def get_model_pdf(report_id: str):
    report = load_report(report_id)
    ml = report.get("ml") if isinstance(report.get("ml"), dict) else None
    path = report_dir(report_id) / "model_report.pdf"
    if not ml or not ml.get("model_report_available") or not path.exists():
        raise HTTPException(status_code=404, detail="A model performance PDF is not available for this report.")
    base = safe_pdf_name(report)
    filename = base[:-4] + "_model_report.pdf" if base.lower().endswith(".pdf") else base + "_model_report.pdf"
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        headers={"Cache-Control": "private, max-age=0, must-revalidate"},
    )


@app.get("/api/reports/{report_id}/model.joblib")
async def get_model_artifact(report_id: str):
    report = load_report(report_id)
    ml = report.get("ml") if isinstance(report.get("ml"), dict) else None
    path = report_dir(report_id) / "models" / "best_model.joblib"
    if not ml or not path.is_file():
        raise HTTPException(status_code=404, detail="No trained model artifact is available for this report.")
    requested = (ml.get("model_file") or {}).get("name") or "lumen_model.joblib"
    if not str(requested).lower().endswith(".joblib"):
        requested = "lumen_model.joblib"
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=_download_name(requested, f"lumen_model_{report_id}.joblib"),
        headers={"Cache-Control": "private, max-age=0, must-revalidate"},
    )


_CHART_FILE_RE = re.compile(r"^(chart_\d+_[a-z]+|ml_\d+_[a-z_]+)\.png$")


@app.get("/api/reports/{report_id}/charts/{filename}")
async def get_chart(report_id: str, filename: str):
    report_dir(report_id)  # validates the id format
    if not _CHART_FILE_RE.match(filename):
        raise HTTPException(status_code=404, detail="Chart not found.")
    path = report_dir(report_id) / "charts" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Chart not found.")
    return FileResponse(
        path,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.get("/{full_path:path}", include_in_schema=False)
async def frontend_fallback(full_path: str):
    # The single-page UI uses hash routes, so this is mostly for convenience
    # links and development assets. API paths never reach this branch.
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")
    candidate = (WEB_DIR / full_path).resolve()
    root = WEB_DIR.resolve()
    if root in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    if "." in Path(full_path).name:
        raise HTTPException(status_code=404, detail="Not found")
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=503, detail="The web interface has not been built yet.")
    return FileResponse(index_path, media_type="text/html", headers={"Cache-Control": "no-cache"})
