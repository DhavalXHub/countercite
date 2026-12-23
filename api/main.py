"""Entry point for the hosted API (Vercel service rooted in this folder)."""

import os
from pathlib import Path

os.environ.setdefault("MODEL_DIR", str(Path(__file__).parent / "models"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # the models are bundled by build.py

from countercite.app import from_env  # noqa: E402

app = from_env()
