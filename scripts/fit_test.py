"""Do the embedder and reranker fit a Vercel Python function? Run: python scripts/fit_test.py"""

import os
import platform
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psutil  # noqa: E402
from countercite import models  # noqa: E402

PASSAGE = "We study low rank adaptation of large language models and quantization. " * 30


def timed(fn, n=10) -> float:
    samples = []
    for _ in range(n):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


process = psutil.Process()
for repo, rev in [(models.EMBED_REPO, models.EMBED_REV), (models.RERANK_REPO, models.RERANK_REV)]:
    from huggingface_hub import hf_hub_download

    for name in ("tokenizer.json", models.ONNX_FILE):
        hf_hub_download(repo, name, revision=rev, cache_dir=os.environ.get("MODEL_DIR"))

base = process.memory_info().rss
start = time.perf_counter()
models.embed(["warm up"])
models.rerank("warm up", ["warm up"])
load_ms = (time.perf_counter() - start) * 1000
query_ms = timed(lambda: models.embed(["how does QLoRA save memory?"], query=True))
rerank_ms = timed(lambda: models.rerank("how does QLoRA save memory?", [PASSAGE] * 20), n=3)
info = process.memory_info()

files = sum(
    os.path.getsize(
        __import__("huggingface_hub").hf_hub_download(
            r, n, revision=v, cache_dir=os.environ.get("MODEL_DIR")
        )
    )
    for r, v in [(models.EMBED_REPO, models.EMBED_REV), (models.RERANK_REPO, models.RERANK_REV)]
    for n in ("tokenizer.json", models.ONNX_FILE)
)
print(f"machine: {platform.system()} {platform.machine()}, ONNX threads: 1")
print(f"model files: {files / 1e6:.0f} MB")
print(f"model load (files cached): {load_ms:.0f} ms")
print(f"embed one query: {query_ms:.0f} ms median")
print(
    f"rerank 20 passages (~{models.count_tokens(PASSAGE)} tokens each): {rerank_ms:.0f} ms median"
)
print(f"process memory: {info.rss / 1e6:.0f} MB (before loading: {base / 1e6:.0f} MB)")
peak = getattr(info, "peak_wset", None)
if peak:
    print(f"peak memory: {peak / 1e6:.0f} MB")
