"""Generate the bundled sample datasets."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.samples import ensure_samples  # noqa: E402


if __name__ == "__main__":
    ensure_samples()
    print("Sample datasets are ready in", ROOT / "samples")
