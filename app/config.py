"""Application configuration and paths."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
SAMPLE_DIR = BASE_DIR / "samples"
DATA_DIR = Path(os.getenv("LUMEN_DATA_DIR", str(BASE_DIR / "data")))
REPORTS_DIR = DATA_DIR / "reports"

APP_NAME = "Lumen"
APP_TAGLINE = "Automated statistical reports"
ALPHA = 0.05
MAX_UPLOAD_BYTES = 250 * 1024 * 1024
MAX_UPLOAD_MB = MAX_UPLOAD_BYTES // (1024 * 1024)
MAX_ROWS = 1_000_000
ALLOWED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}
SPARSE_THRESHOLD = 0.5

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()
LLM_TIMEOUT_SECONDS = float(os.getenv("LUMEN_LLM_TIMEOUT", "240"))

# Small instruction-following models with reliable structured output. The first
# installed model in this list wins unless OLLAMA_MODEL is explicitly set.
MODEL_PREFERENCE = [
    "qwen3.5:2b",
    "gemma4:e2b",
    "qwen3:4b",
    "qwen3:1.7b",
    "llama3.2:3b",
    "gemma3:4b",
    "llama3.2:1b",
    "phi4-mini",
    "gemma4:12b",
]

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(SAMPLE_DIR, exist_ok=True)
