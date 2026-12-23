"""ONNX embedder and reranker. Ingestion and queries must use this same module."""

import os
from functools import lru_cache

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

# Pinned revisions. Base models: BAAI/bge-small-en-v1.5 (MIT),
# cross-encoder/ms-marco-MiniLM-L-6-v2 (Apache-2.0).
EMBED_REPO = "Xenova/bge-small-en-v1.5"
EMBED_REV = "ea104dacec62c0de699686887e3f920caeb4f3e3"
RERANK_REPO = "Xenova/ms-marco-MiniLM-L-6-v2"
RERANK_REV = "a09144355adeed5f58c8ed011d209bf8ee5a1fec"
ONNX_FILE = "onnx/model_quantized.onnx"

EMBED_DIM = 384
EMBED_ID = f"{EMBED_REPO}@{EMBED_REV[:8]}"  # stored with each vector and in cache keys
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache
def _load(repo: str, rev: str) -> tuple[Tokenizer, ort.InferenceSession]:
    model_dir = os.environ.get("MODEL_DIR") or None
    path = lambda name: hf_hub_download(repo, name, revision=rev, cache_dir=model_dir)  # noqa: E731
    tokenizer = Tokenizer.from_file(path("tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = int(os.environ.get("ONNX_THREADS", "1"))
    options.enable_cpu_mem_arena = False  # otherwise memory stays at its peak size
    session = ort.InferenceSession(path(ONNX_FILE), options, providers=["CPUExecutionProvider"])
    return tokenizer, session


def _run(repo: str, rev: str, inputs: list) -> np.ndarray:
    tokenizer, session = _load(repo, rev)
    enc = tokenizer.encode_batch(inputs)
    feed = {
        "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
        "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
        "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64),
    }
    return session.run(None, feed)[0]


def embed(texts: list[str], *, query: bool = False, batch: int = 16) -> np.ndarray:
    """Unit-length vectors, one row per text."""
    if query:
        texts = [QUERY_PREFIX + t for t in texts]
    rows = [
        _run(EMBED_REPO, EMBED_REV, texts[i : i + batch])[:, 0] for i in range(0, len(texts), batch)
    ]
    if not rows:
        return np.empty((0, EMBED_DIM), dtype=np.float32)
    out = np.vstack(rows)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def rerank(question: str, passages: list[str]) -> list[float]:
    """Relevance score per passage; higher is better."""
    if not passages:
        return []
    pairs = [(question, p) for p in passages]
    # small batches keep peak memory low on a 2 GB function
    return [
        float(row[0])
        for i in range(0, len(pairs), 4)
        for row in _run(RERANK_REPO, RERANK_REV, pairs[i : i + 4])
    ]


@lru_cache
def _counter() -> Tokenizer:
    """A copy without truncation or padding, for measuring chunk sizes."""
    counter = Tokenizer.from_str(_load(EMBED_REPO, EMBED_REV)[0].to_str())
    counter.no_truncation()
    counter.no_padding()
    return counter


def count_tokens(text: str) -> int:
    return len(_counter().encode(text, add_special_tokens=False).ids)
