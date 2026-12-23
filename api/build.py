"""Run once at deploy time: put the pinned model files inside the function bundle."""

import os
import shutil
from pathlib import Path

models_dir = Path(__file__).parent / "models"
os.environ["MODEL_DIR"] = str(models_dir)

from countercite import models  # noqa: E402

models.embed(["build"])
models.rerank("build", ["build"])
# The download cache links file names to blobs; keep plain files, which every bundler copies.
for link in [p for p in models_dir.rglob("*") if p.is_symlink()]:
    target = link.resolve()
    link.unlink()
    shutil.move(target, link)
print("models ready:", sum(p.stat().st_size for p in models_dir.rglob("*") if p.is_file()), "bytes")
