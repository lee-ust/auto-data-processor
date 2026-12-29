"""FastAPI application for Lumen."""

from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import (
    ALLOWED_EXTENSIONS,
    APP_NAME,
    MAX_UPLOAD_BYTES,
    REPORTS_DIR,
    WEB_DIR,
)
from .ingest import DataError
from .llm import ollama_status
from .samples import SAMPLES, ensure_samples, sample_catalog
from .service import build_report, build_sample_report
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
    return {
        "status": "ok",
        "name": APP_NAME,
        "version": __version__,
        "ollama": ollama,
        "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
        "accepted_extensions": sorted(ALLOWED_EXTENSIONS),
    }


@app.get("/api/samples")
async def samples():
    return {"samples": sample_catalog()}


@app.post("/api/reports")
async def create_report(
    file: UploadFile = File(...),
    sheet: str | None = Form(default=None),
):
    filename = Path(file.filename or "upload").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise DataError(
            "Unsupported file type. Upload a .csv, .tsv, .xlsx, or .xls file."
        )
    chunks = bytearray()
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        chunks.extend(chunk)
        if len(chunks) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="The file is larger than the 50 MB upload limit.")
    await file.close()
    if not chunks:
        raise DataError("The uploaded file is empty.")
    data = bytes(chunks)
    sheet_value = sheet.strip() if isinstance(sheet, str) and sheet.strip() else None
    logger.info("Analysing upload %s (%d bytes)", filename, len(data))
    report = build_report(data, filename, sheet=sheet_value)
    logger.info(
        "Report %s ready: %s tests, %s significant; planner=%s",
        report["id"],
        report["significance"]["n_tests"],
        report["significance"]["n_significant"],
        report["model"]["source"],
    )
    return report


@app.post("/api/samples/{sample_key}/reports")
async def create_sample_report(sample_key: str):
    if sample_key not in SAMPLES:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")
    logger.info("Analysing sample %s", sample_key)
    report = build_sample_report(sample_key)
    logger.info(
        "Sample report %s ready: %s tests, %s significant; planner=%s",
        report["id"],
        report["significance"]["n_tests"],
        report["significance"]["n_significant"],
        report["model"]["source"],
    )
    return report


@app.get("/api/reports")
async def reports_index():
    items = list_reports(limit=18)
    return {"reports": items, "total": len(items)}


@app.get("/api/reports/{report_id}")
async def get_report(report_id: str):
    return load_report(report_id)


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


_CHART_FILE_RE = re.compile(r"^chart_\d+_[a-z]+\.png$")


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
